# Revisão de direitos por documento

Este registro é uma barreira de revisão humana, não uma decisão jurídica automatizada. Uma linha representa um arquivo/documento específico. Nunca aprove um dataset inteiro apenas pelo cartão do conjunto.

Cabeçalho TSV obrigatório (18 campos, nesta ordem):

```text
filename	work_title	author	translator	publication_year	source_url	work_rights_status	translation_rights_status	license	license_evidence_url	training_permission	commercial_use_permission	checkpoint_distribution_permission	attribution_obligations	decision	reviewed_at	reviewer	rights_note
```

Valores e requisitos:
- `work_rights_status`: `verified_public_domain` ou `verified_license`.
- `translation_rights_status`: os mesmos valores, ou `not_applicable` somente quando a fonte não for uma tradução.
- `license`: atualmente apenas `CC0-1.0` ou `Public-Domain`, conforme a allowlist conservadora do importador.
- `training_permission`: deve ser `yes`.
- `commercial_use_permission`: deve ser `yes`; `no`, desconhecido ou ambíguo bloqueia a aprovação.
- `checkpoint_distribution_permission`: deve ser `yes`; a revisão deve considerar a distribuição dos pesos do modelo resultante, não apenas o acesso ao texto.
- `attribution_obligations`: descreva obrigações aplicáveis (ou por que nenhuma se aplica) e como serão cumpridas. Não deixe em branco.
- `decision`: deve ser `approve`.
- As URLs da fonte e da evidência de licença devem usar HTTPS.
- `publication_year` deve conter somente dígitos.
- `reviewed_at` deve ser uma data ISO; revisor e nota fundamentada são obrigatórios.

O revisor deve verificar independentemente a obra exata, edição, autoria, tradutor (quando houver), registro original, termos aplicáveis e compatibilidade com treinamento, eventual uso comercial e distribuição do checkpoint. Se qualquer fato estiver desconhecido, em disputa ou sem evidência, não aprove o documento. Domínio público da obra original não libera automaticamente traduções, edições posteriores, prefácios, notas, ilustrações ou capas.

A lista CC0-1.0 / Public-Domain não é uma conclusão jurídica por si só. O validador só verifica que a pessoa revisora registrou explicitamente as permissões e evidências exigidas; não verifica se essa conclusão está correta. Uma licença CC0 declarada não substitui a checagem de direitos de terceiros e proveniência.

Execute:

```bash
python scripts/validate_rights_registry.py --registry data/rights_registry.tsv --export-allowlist data/allowlist.tsv
```

Somente um registro completo e válido exporta allowlist. Não coloque dados pessoais sensíveis no registro.
