"""Train the first experimental HARUNEXA decoder-only baseline from scratch."""
from __future__ import annotations

import argparse
import json
import math
import os
import random
import tempfile
import time
from pathlib import Path

import torch

from training.data import EOS_ID, VOCAB_SIZE, decode_tokens, encode_text, load_texts, load_token_stream
from training.tokenizer import ByteBPETokenizer, load_tokenizer
from training.model import HarunexaGPT, ModelConfig
from training.authorization import validate_training_authorization


def choose_device(requested: str) -> torch.device:
    if requested != "auto":
        return torch.device(requested)
    if torch.cuda.is_available():
        return torch.device("cuda")
    if hasattr(torch.backends, "mps") and torch.backends.mps.is_available():
        return torch.device("mps")
    return torch.device("cpu")


def sample_batch(data: torch.Tensor, batch_size: int, block_size: int, device: torch.device):
    """Sample next-token windows, including the final valid start position."""
    if data.ndim != 1:
        raise ValueError("training data must be a one-dimensional token stream")
    if batch_size < 1 or block_size < 1:
        raise ValueError("batch_size and block_size must be positive")
    max_start = data.numel() - block_size - 1
    if max_start < 0:
        raise ValueError("training data must contain at least block_size + 2 tokens")
    starts = torch.randint(0, max_start + 1, (batch_size,))
    offsets = torch.arange(block_size)
    x = torch.stack([data[start + offsets] for start in starts])
    y = torch.stack([data[start + offsets + 1] for start in starts])
    return x.to(device), y.to(device)


@torch.no_grad()
def evaluate(model, train_data, valid_data, batch_size, block_size, device, batches):
    """Evaluate fixed, evenly spaced windows so metrics are comparable between steps."""
    was_training = model.training
    model.eval()
    scores = {}
    try:
        for name, data in (("train", train_data), ("validation", valid_data)):
            max_start = data.numel() - block_size - 1
            if max_start < 0:
                raise ValueError(f"{name} data is shorter than block_size + 2 tokens")
            count = min(batches, max_start + 1)
            starts = torch.linspace(0, max_start, steps=count).round().long().tolist()
            losses = []
            offsets = torch.arange(block_size)
            for start in starts:
                x = data[start + offsets].unsqueeze(0).to(device)
                y = data[start + offsets + 1].unsqueeze(0).to(device)
                _, loss, _ = model(x, y)
                losses.append(float(loss.item()))
            scores[name] = sum(losses) / len(losses)
    finally:
        model.train(was_training)
    return scores


def atomic_checkpoint(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{path.name}.", dir=path.parent)
    os.close(fd)
    try:
        torch.save(payload, temp_name)
        os.replace(temp_name, path)
    finally:
        if os.path.exists(temp_name):
            os.unlink(temp_name)


def learning_rate_for_step(step: int, steps: int, learning_rate: float, warmup_steps: int, min_learning_rate: float) -> float:
    """Linear warmup followed by cosine decay; depends only on the step and the planned total."""
    if warmup_steps and step <= warmup_steps:
        return learning_rate * step / warmup_steps
    decay_steps = max(1, steps - warmup_steps)
    progress = min(1.0, max(0.0, (step - warmup_steps) / decay_steps))
    cosine = 0.5 * (1.0 + math.cos(math.pi * progress))
    return min_learning_rate + (learning_rate - min_learning_rate) * cosine


def last_checkpoint_path(output: Path) -> Path:
    """Resumable training state written at every evaluation, next to the best checkpoint."""
    return output.with_suffix(".last.pt")


def resolve_amp(requested: str, device: torch.device) -> bool:
    """Mixed precision is only used on CUDA; 'auto' enables it there and nowhere else."""
    if requested == "on" and device.type != "cuda":
        raise ValueError("--amp on requires a CUDA device")
    return device.type == "cuda" and requested in {"auto", "on"}


def generate_samples(model, tokenizer, prompts, max_new_tokens, device, seed):
    """Generate one short continuation per prompt without disturbing the training RNG stream."""
    if not prompts:
        return []
    cpu_state = torch.get_rng_state()
    cuda_state = torch.cuda.get_rng_state_all() if torch.cuda.is_available() else None
    samples = []
    try:
        for index, prompt in enumerate(prompts):
            prompt_ids = tokenizer.encode(prompt, add_eos=False) if tokenizer is not None else encode_text(prompt)[:-1]
            if not prompt_ids:
                raise ValueError("sample prompts must not be empty")
            torch.manual_seed(seed + index)
            generated = model.generate(
                torch.tensor([prompt_ids], dtype=torch.long, device=device),
                max_new_tokens=max_new_tokens, temperature=0.7, top_k=40,
            )[0, len(prompt_ids):].tolist()
            try:
                text = tokenizer.decode(generated) if tokenizer is not None else decode_tokens(generated)
                undecodable = False
            except (ValueError, UnicodeDecodeError):
                # The strict legacy BPE decoder refuses invalid UTF-8; record that instead of hiding it.
                text, undecodable = "", True
            samples.append({
                "prompt": prompt,
                "text": text,
                "generated_tokens": len(generated),
                "replacement_characters": text.count("\ufffd"),
                "undecodable": undecodable,
            })
    finally:
        torch.set_rng_state(cpu_state)
        if cuda_state is not None:
            torch.cuda.set_rng_state_all(cuda_state)
    return samples


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--train", required=True, type=Path, help="Prepared train.jsonl")
    parser.add_argument("--valid", required=True, type=Path, help="Prepared validation.jsonl")
    parser.add_argument("--manifest", required=True, type=Path, help="Manifest authorizing the exact data files")
    parser.add_argument("--test", type=Path, default=None, help="Optional reserved test.jsonl, included in authorization/split checks")
    parser.add_argument("--output", type=Path, default=Path("checkpoints/harunexa-baseline.pt"))
    parser.add_argument("--steps", type=int, default=1000)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--block-size", type=int, default=128)
    parser.add_argument("--layers", type=int, default=4)
    parser.add_argument("--heads", type=int, default=4)
    parser.add_argument("--width", type=int, default=128)
    parser.add_argument("--dropout", type=float, default=0.1)
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--warmup-steps", type=int, default=0, help="Linear learning-rate warmup steps")
    parser.add_argument("--min-learning-rate", type=float, default=0.0, help="Cosine-decay floor learning rate")
    parser.add_argument("--weight-decay", type=float, default=0.01)
    parser.add_argument("--eval-interval", type=int, default=100)
    parser.add_argument("--eval-batches", type=int, default=10)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--device", default="auto", help="auto, cpu, cuda or mps")
    parser.add_argument("--tokenizer", choices=("byte", "bpe", "fast-bpe"), default="byte", help="byte, legacy Python BPE, or fast Rust-backed byte-level BPE")
    parser.add_argument("--tokenizer-vocab-size", type=int, default=2048)
    parser.add_argument("--tokenizer-min-frequency", type=int, default=2)
    parser.add_argument("--grad-accum-steps", type=int, default=1, help="Micro-batches accumulated per optimizer step; effective batch = batch-size x this value")
    parser.add_argument("--amp", choices=("auto", "on", "off"), default="auto", help="Mixed precision; auto enables it on CUDA only")
    parser.add_argument("--resume", type=Path, default=None, help="Resumable .last.pt state from an interrupted run with the same data, model and tokenizer")
    parser.add_argument("--stop-at-step", type=int, default=None, help="Stop early at this step, keeping the --steps schedule, so a time-limited session can be resumed later")
    parser.add_argument("--sample-prompt", action="append", default=[], help="Prompt to continue at every evaluation; repeat for several prompts")
    parser.add_argument("--sample-tokens", type=int, default=80, help="Maximum new tokens for each --sample-prompt")
    args = parser.parse_args(argv)

    try:
        authorization = validate_training_authorization(
            args.manifest, args.train, args.valid, args.test
        )
    except (OSError, ValueError, PermissionError) as exc:
        parser.error(f"Training blocked by authorization gate: {exc}")

    if min(args.steps, args.batch_size, args.eval_interval, args.eval_batches) < 1:
        parser.error("steps, batch-size, eval-interval and eval-batches must be positive")
    if args.learning_rate <= 0:
        parser.error("learning-rate must be positive")
    if args.warmup_steps < 0 or args.warmup_steps >= args.steps:
        parser.error("warmup-steps must be non-negative and smaller than steps")
    if args.min_learning_rate < 0 or args.min_learning_rate > args.learning_rate:
        parser.error("min-learning-rate must be between zero and learning-rate")
    if args.grad_accum_steps < 1 or args.sample_tokens < 1:
        parser.error("grad-accum-steps and sample-tokens must be positive")
    if args.stop_at_step is not None and not 1 <= args.stop_at_step <= args.steps:
        parser.error("stop-at-step must be between 1 and steps")
    if any(not prompt.strip() for prompt in args.sample_prompt):
        parser.error("sample-prompt must not be empty")

    random.seed(args.seed)
    torch.manual_seed(args.seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(args.seed)

    device = choose_device(args.device)
    try:
        use_amp = resolve_amp(args.amp, device)
    except ValueError as exc:
        parser.error(str(exc))

    resume_state = None
    if args.resume is not None:
        try:
            resume_state = torch.load(args.resume, map_location="cpu", weights_only=True)
        except Exception as exc:  # unreadable or unsafe file: refuse instead of restarting silently
            parser.error(f"cannot read resume state: {exc}")
        if not isinstance(resume_state, dict) or resume_state.get("resumable") is not True:
            parser.error("resume file is not a resumable .last.pt training state")
        # Fail closed: a resumed run must continue on exactly the authorized data it started with.
        if resume_state.get("training_args", {}).get("manifest_sha256") != authorization["manifest_sha256"]:
            parser.error("resume state was created with a different authorization manifest")
        if resume_state.get("step", 0) >= args.steps:
            parser.error("resume state already reached --steps")

    tokenizer = None
    if resume_state is not None:
        # Reuse the stored tokenizer; never relearn merges for a run that already has weights.
        stored_tokenizer = resume_state.get("tokenizer", {})
        expected_type = {"byte": "utf8-byte", "bpe": "byte-bpe", "fast-bpe": "fast-byte-bpe"}[args.tokenizer]
        if stored_tokenizer.get("type") != expected_type:
            parser.error("resume state was created with a different tokenizer type")
        try:
            tokenizer = load_tokenizer(stored_tokenizer)
        except (ValueError, RuntimeError) as exc:
            parser.error(f"cannot load tokenizer from resume state: {exc}")
        vocab_size = tokenizer.vocab_size if tokenizer is not None else VOCAB_SIZE
    elif args.tokenizer in {"bpe", "fast-bpe"}:
        if args.tokenizer_vocab_size < VOCAB_SIZE or args.tokenizer_min_frequency < 2:
            parser.error("BPE vocab size must be >= 257 and min frequency >= 2")
        # Learn tokenizer only from the training split to avoid validation leakage.
        training_texts = load_texts(args.train)
        if args.tokenizer == "fast-bpe":
            from training.fast_tokenizer import FastByteBPETokenizer
            tokenizer = FastByteBPETokenizer.train(
                training_texts,
                vocab_size=args.tokenizer_vocab_size,
                min_frequency=args.tokenizer_min_frequency,
            )
        else:
            tokenizer = ByteBPETokenizer.train(
                training_texts,
                vocab_size=args.tokenizer_vocab_size,
                min_frequency=args.tokenizer_min_frequency,
            )
        tokenizer_path = args.output.with_suffix(".tokenizer.json")
        tokenizer.save(tokenizer_path)
        vocab_size = tokenizer.vocab_size
    else:
        vocab_size = VOCAB_SIZE
    train_tokens = torch.tensor(load_token_stream(args.train, tokenizer), dtype=torch.long)
    valid_tokens = torch.tensor(load_token_stream(args.valid, tokenizer), dtype=torch.long)
    if train_tokens.numel() < args.block_size + 2 or valid_tokens.numel() < args.block_size + 2:
        parser.error("train and validation files each need at least block-size + 2 tokens")

    config = ModelConfig(
        vocab_size=vocab_size,
        block_size=args.block_size,
        n_layer=args.layers,
        n_head=args.heads,
        n_embd=args.width,
        dropout=args.dropout,
    )
    try:
        config.validate()
    except ValueError as exc:
        parser.error(str(exc))

    if resume_state is not None and resume_state.get("model_config") != config.to_dict():
        parser.error("resume state was created with a different model configuration")

    model = HarunexaGPT(config).to(device)
    optimizer = torch.optim.AdamW(model.parameters(), lr=args.learning_rate, weight_decay=args.weight_decay)
    scaler = torch.cuda.amp.GradScaler(enabled=True) if use_amp else None
    start_step = 0
    best_validation = math.inf
    if resume_state is not None:
        model.load_state_dict(resume_state["model_state_dict"])
        optimizer.load_state_dict(resume_state["optimizer_state_dict"])
        if scaler is not None and resume_state.get("scaler_state_dict"):
            scaler.load_state_dict(resume_state["scaler_state_dict"])
        start_step = int(resume_state["step"])
        best_validation = float(resume_state["best_validation_loss"])
        torch.set_rng_state(resume_state["torch_rng_state"])
    parameter_count = sum(parameter.numel() for parameter in model.parameters())
    metrics_path = args.output.with_suffix(".metrics.jsonl")
    metrics_path.parent.mkdir(parents=True, exist_ok=True)

    print(json.dumps({
        "event": "training_started",
        "device": str(device),
        "parameters": parameter_count,
        "train_tokens": train_tokens.numel(),
        "validation_tokens": valid_tokens.numel(),
        "config": config.to_dict(),
        "tokenizer": args.tokenizer,
        "tokenizer_vocab_size": vocab_size,
        "data_authorization": authorization,
        "grad_accum_steps": args.grad_accum_steps,
        "effective_batch_size": args.batch_size * args.grad_accum_steps,
        "mixed_precision": use_amp,
        "resumed_from_step": start_step,
        "warning": "Experimental baseline; not a production or GPT-scale model.",
    }, ensure_ascii=False), flush=True)

    started = time.time()
    final_step = args.stop_at_step if args.stop_at_step is not None else args.steps
    last_path = last_checkpoint_path(args.output)

    def checkpoint_payload(step: int) -> dict:
        return {
            "data_authorization": authorization,
            "model_state_dict": model.state_dict(),
            "optimizer_state_dict": optimizer.state_dict(),
            "model_config": config.to_dict(),
            "step": step,
            "best_validation_loss": best_validation,
            "seed": args.seed,
            "tokenizer": tokenizer.to_dict() if tokenizer is not None else {"type": "utf8-byte", "vocab_size": VOCAB_SIZE, "eos_id": EOS_ID},
            "training_args": {
                "train": str(args.train), "valid": str(args.valid),
                "manifest": str(args.manifest),
                "manifest_sha256": authorization["manifest_sha256"],
                "test": str(args.test) if args.test else None,
                "output": str(args.output), "steps": args.steps,
                "batch_size": args.batch_size, "block_size": args.block_size,
                "layers": args.layers, "heads": args.heads, "width": args.width,
                "dropout": args.dropout, "learning_rate": args.learning_rate, "warmup_steps": args.warmup_steps,
                "min_learning_rate": args.min_learning_rate, "weight_decay": args.weight_decay,
                "eval_interval": args.eval_interval, "eval_batches": args.eval_batches,
                "seed": args.seed, "device": str(device),
                "tokenizer": args.tokenizer,
                "tokenizer_vocab_size": vocab_size,
                "tokenizer_min_frequency": args.tokenizer_min_frequency,
                "grad_accum_steps": args.grad_accum_steps,
                "mixed_precision": use_amp,
            },
        }

    # Append on resume so the metrics history of the interrupted run is preserved.
    with metrics_path.open("a" if resume_state is not None else "w", encoding="utf-8") as metrics_file:
        for step in range(start_step + 1, final_step + 1):
            current_lr = learning_rate_for_step(
                step, args.steps, args.learning_rate, args.warmup_steps, args.min_learning_rate
            )
            for parameter_group in optimizer.param_groups:
                parameter_group["lr"] = current_lr
            optimizer.zero_grad(set_to_none=True)
            for _ in range(args.grad_accum_steps):
                x, y = sample_batch(train_tokens, args.batch_size, args.block_size, device)
                if use_amp:
                    with torch.autocast(device_type="cuda", dtype=torch.float16):
                        _, loss, _ = model(x, y)
                    scaler.scale(loss / args.grad_accum_steps).backward()
                else:
                    _, loss, _ = model(x, y)
                    (loss / args.grad_accum_steps).backward()
            if use_amp:
                scaler.unscale_(optimizer)
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                scaler.step(optimizer)
                scaler.update()
            else:
                torch.nn.utils.clip_grad_norm_(model.parameters(), 1.0)
                optimizer.step()

            if step % args.eval_interval == 0 or step == final_step:
                scores = evaluate(
                    model, train_tokens, valid_tokens, args.batch_size,
                    args.block_size, device, args.eval_batches,
                )
                record = {
                    "step": step,
                    "train_loss": scores["train"],
                    "validation_loss": scores["validation"],
                    "validation_perplexity": math.exp(min(scores["validation"], 20)),
                    "elapsed_seconds": round(time.time() - started, 2),
                    "learning_rate": current_lr,
                }
                if args.sample_prompt:
                    record["samples"] = generate_samples(
                        model, tokenizer, args.sample_prompt, args.sample_tokens, device, args.seed
                    )
                metrics_file.write(json.dumps(record, ensure_ascii=False) + "\n")
                metrics_file.flush()
                print(json.dumps(record, ensure_ascii=False), flush=True)

                if scores["validation"] < best_validation:
                    best_validation = scores["validation"]
                    atomic_checkpoint(args.output, checkpoint_payload(step))

                # Always keep the latest state so an interrupted session can continue exactly.
                atomic_checkpoint(last_path, {
                    **checkpoint_payload(step),
                    "resumable": True,
                    "scaler_state_dict": scaler.state_dict() if scaler is not None else None,
                    "torch_rng_state": torch.get_rng_state(),
                })

    print(json.dumps({
        "event": "training_finished",
        "checkpoint": str(args.output),
        "metrics": str(metrics_path),
        "resume_state": str(last_path),
        "last_step": final_step,
        "planned_steps": args.steps,
        "best_validation_loss": best_validation,
    }, ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()
