#!/usr/bin/env python3
"""Tiny byte-level causal LM baseline. Requires PyTorch; intended for experiments only."""
from __future__ import annotations
import argparse, json, math, random
from pathlib import Path
import torch
from torch import nn

class ByteGPT(nn.Module):
    def __init__(self, vocab=256, width=256, heads=4, layers=4, context=256, dropout=0.1):
        super().__init__()
        self.context=context
        self.token=nn.Embedding(vocab,width)
        self.position=nn.Embedding(context,width)
        block=nn.TransformerEncoderLayer(d_model=width,nhead=heads,dim_feedforward=4*width,
            dropout=dropout,batch_first=True,norm_first=True,activation="gelu")
        self.blocks=nn.TransformerEncoder(block,num_layers=layers,enable_nested_tensor=False)
        self.norm=nn.LayerNorm(width)
        self.output=nn.Linear(width,vocab,bias=False)
        self.output.weight=self.token.weight
    def forward(self,x):
        _,length=x.shape
        pos=torch.arange(length,device=x.device)
        h=self.token(x)+self.position(pos)[None,:,:]
        mask=torch.triu(torch.ones(length,length,device=x.device,dtype=torch.bool),diagonal=1)
        h=self.blocks(h,mask=mask)
        return self.output(self.norm(h))

def load_bytes(path):
    rows=[]
    with Path(path).open(encoding="utf-8") as f:
        for line in f:
            obj=json.loads(line); text=obj.get("text")
            if isinstance(text,str) and text: rows.append(text.encode("utf-8"))
    if not rows: raise ValueError(f"Nenhum texto válido em {path}")
    return torch.tensor([b for row in rows for b in row],dtype=torch.long)

def batch(data, batch_size, context, device):
    max_start=len(data)-context-1
    if max_start<1: raise ValueError("Corpus menor que o contexto configurado.")
    starts=torch.randint(0,max_start,(batch_size,))
    x=torch.stack([data[i:i+context] for i in starts])
    y=torch.stack([data[i+1:i+context+1] for i in starts])
    return x.to(device),y.to(device)

def main():
    p=argparse.ArgumentParser()
    p.add_argument("--train",required=True);p.add_argument("--valid",required=True)
    p.add_argument("--steps",type=int,default=1000);p.add_argument("--out",default="artifacts/harunexa-bytegpt.pt")
    p.add_argument("--config",default="training/config.json")
    a=p.parse_args()
    if a.steps<1: p.error("--steps deve ser positivo")
    cfg=json.loads(Path(a.config).read_text(encoding="utf-8"))
    random.seed(cfg["seed"]);torch.manual_seed(cfg["seed"])
    device="cuda" if torch.cuda.is_available() else "cpu"
    train=load_bytes(a.train);valid=load_bytes(a.valid)
    model=ByteGPT(vocab=cfg["vocab_size"],width=cfg["d_model"],heads=cfg["n_heads"],layers=cfg["n_layers"],context=cfg["context_length"],dropout=cfg["dropout"]).to(device)
    opt=torch.optim.AdamW(model.parameters(),lr=cfg["learning_rate"],weight_decay=cfg["weight_decay"])
    batch_size=cfg["batch_size"];context=cfg["context_length"]
    for step in range(1,a.steps+1):
        model.train();x,y=batch(train,batch_size,context,device)
        logits=model(x);loss=nn.functional.cross_entropy(logits.reshape(-1,256),y.reshape(-1))
        opt.zero_grad(set_to_none=True);loss.backward();nn.utils.clip_grad_norm_(model.parameters(),1.0);opt.step()
        if step%100==0 or step==1:
            model.eval()
            with torch.no_grad():
                vx,vy=batch(valid,min(batch_size,4),context,device)
                vl=nn.functional.cross_entropy(model(vx).reshape(-1,256),vy.reshape(-1))
            print(json.dumps({"step":step,"train_loss":round(loss.item(),4),"validation_loss":round(vl.item(),4),"validation_perplexity":round(math.exp(min(vl.item(),20)),3),"device":device}))
    out=Path(a.out);out.parent.mkdir(parents=True,exist_ok=True)
    torch.save({"state_dict":model.cpu().state_dict(),"config":cfg,"training_steps":a.steps,"tokenization":"raw UTF-8 bytes"},out)
    print(f"Checkpoint salvo em {out}. Avalie antes de qualquer uso.")

if __name__=="__main__": main()
