# Alquimista

Recebe recibos e boletos, usa IA para ler os dados e confere o resultado com regras de código. O que gera dúvida vai para uma pessoa revisar.

**A IA lê o documento, mas não decide se ele está certo.** Quem aprova ou manda para revisão são regras que podem ser testadas.

> Em desenvolvimento. Já funcionam a leitura de recibos com o Gemini, as regras, a tela de revisão e a exportação em CSV. A qualidade da leitura ainda não foi medida, e os boletos ainda não entraram.

## Como rodar

Precisa do [Docker](https://www.docker.com/products/docker-desktop/).

```powershell
docker compose up --build
```

Abra http://localhost:8000 e envie um recibo de `avaliacao/ajuste`. A documentação da API fica em http://localhost:8000/docs.

Sem configurar nada, um **extrator falso** faz o papel da IA: ele reconhece os recibos fictícios e devolve o gabarito. Qualquer outro arquivo termina em `erro`. Para ler com IA de verdade, veja a próxima seção.

Para desligar, use `docker compose down`. Os dados continuam salvos.

## Como usar a IA

A leitura com IA usa o Gemini 3.5 Flash-Lite, do Google, no plano gratuito.

1. Crie uma chave no [Google AI Studio](https://aistudio.google.com), sem ativar a cobrança.
2. Na raiz do projeto, copie `.env.example` para `.env`.
3. No `.env`, use `EXTRATOR=gemini` e coloque a chave em `GEMINI_API_KEY`.
4. Rode `docker compose up --build` e envie um recibo em http://localhost:8000.

> **Envie só documentos fictícios.** No plano gratuito, o Google pode usar e revisar o que for enviado. O `.env` fica fora do Git, mas a chave continua sendo um segredo.

Os limites de uso aparecem no AI Studio. Quando passam, o documento termina em `erro` e pode ser reprocessado depois. Cada leitura deixa no log o modelo, a versão das instruções, os tokens e o tempo:

```powershell
docker compose logs api
```

## Como testar

Todos os testes, com PostgreSQL de verdade e sem chave de IA:

```powershell
docker compose run --build --rm testes
```

Para rodar fora do Docker, com Python 3.12 ou mais novo:

```powershell
docker compose up -d banco
cd backend
py -m venv .venv
.venv\Scripts\python -m pip install -e ".[dev]"
.venv\Scripts\python -m pytest
```

Com o banco desligado, os testes da API são pulados.

Testes, formatação e tipos da tela, com Node 24:

```powershell
cd frontend
npm ci
npm test
npm run lint
```

Para mexer na tela com recarga automática, deixe o Docker ligado e rode `npm run dev` na pasta `frontend`. A tela abre em http://localhost:5173 e repassa as chamadas para a API.

## Fluxo

```mermaid
flowchart LR
    A[Arquivo] --> B{Tipo, tamanho e páginas}
    B -- não aceito --> R[Recusado]
    B -- ok --> C{Já enviado?}
    C -- sim --> D[Documento existente]
    C -- não --> E[Extrator]
    E -- falhou --> F[erro]
    F -- tentar de novo --> E
    E -- campos --> G{Regras}
    G -- sem motivos --> H[aprovado]
    G -- com motivos --> I[em_revisao]
    I -- pessoa corrige e aprova --> H
    I -- pessoa rejeita --> J[rejeitado]
    H --> K[CSV]
```

- **Arquivo:** aceita PDF, JPG e PNG de até 10 MB, com até 3 páginas. O tipo é conferido pelo conteúdo, não pela extensão.
- **Repetido:** o hash SHA-256 identifica o mesmo arquivo, mesmo com outro nome.
- **Troca de extrator:** o sistema só conhece a interface `ExtratorDocumento`, em `backend/alquimista/extracao/contrato.py`.
- **IA:** o extrator do Gemini manda o arquivo com instruções e um formato fixo de resposta. Campo que não aparece vem como `null`. Resposta fora do formato vira `erro`, sem chegar às regras.
- **Banco:** cada campo guarda o valor extraído e o corrigido em colunas separadas.

## Revisão e exportação

Na tela, a pessoa vê o documento ao lado dos campos. Os campos com problema ficam marcados, e a cada correção as regras conferem de novo.

- **Correção:** o valor lido pela IA nunca é apagado. O que a pessoa muda fica na coluna de correção, e a tela mostra o que a IA tinha lido.
- **O que impede aprovar:** campo obrigatório vazio, valor ilegível ou não positivo e data impossível. Sem isso, o documento não serve para a exportação.
- **O que é só aviso:** CPF ou CNPJ que não confere, data fora do período, valor por extenso diferente e possível duplicata. A pessoa olha o documento e decide.
- **Uma decisão por documento:** só um documento em revisão pode ser aprovado ou rejeitado. Se duas pessoas decidirem ao mesmo tempo, vale a primeira.
- **Documento na tela:** o servidor transforma as páginas do PDF em imagens. O navegador nunca abre o PDF enviado.
- **CSV:** só os aprovados, separado por `;`, com vírgula nos centavos e data no formato brasileiro, como o Excel em português espera. Texto que começa com `=`, `+`, `-` ou `@` recebe um `'` na frente, para a planilha não o executar como fórmula.

## Regras

Um documento só é aprovado quando nenhuma regra encontra problema. Cada problema vira um motivo, ligado ao campo que precisa de atenção.

| Regra | Arquivo em `backend/alquimista/regras` |
|---|---|
| Dígitos de CPF e CNPJ, inclusive alfanumérico | `cpf_cnpj.py` |
| Dígitos, valor e vencimento da linha digitável | `linha_digitavel.py` |
| Formato de valores (`Decimal`) e datas | `leitura.py` |
| Valor por extenso igual ao valor em números | `extenso.py` |
| Possível duplicata | `duplicata.py` |
| Campos obrigatórios, limites e decisão final | `avaliacao.py` |

### Escolhas do projeto

- Todos os campos são obrigatórios, menos o valor por extenso, que nem todo recibo traz. Se faltar algum obrigatório, o documento vai para revisão.
- Recibo com data futura ou com mais de 5 anos vai para revisão. No boleto, o vencimento pode estar até 5 anos antes ou depois de hoje.
- O recibo não tem número, então a duplicata compara emitente, valor e data.
- CPF e CNPJ com todos os caracteres iguais são recusados, mesmo quando passam na conta.

### Leitura com IA

- **A IA só copia.** As instruções dizem que o texto do documento é dado, não ordem. Mesmo se a IA obedecer a um recado no documento, ela só consegue preencher campos de texto, e as regras decidem.
- **Instruções versionadas:** ficam em `backend/alquimista/extracao/instrucoes.py`, com o número da versão. Cada rodada da avaliação vai registrar a versão usada.
- **Sem histórico no Google:** cada pedido vai com `store=False`.
- **Novas tentativas:** a biblioteca tenta até 3 vezes quando o Google limita ou falha.

### Limites

- Os dígitos verificadores mostram que um número é bem formado, não que ele existe ou pertence ao emitente.
- No boleto, o verificador geral usa o dígito 1 para três resultados diferentes. Por isso, alguns erros de leitura no valor ou no vencimento podem passar por ele.
- No recibo sem valor por extenso, nenhuma regra percebe um valor lido errado que continue plausível. O mesmo vale para uma data errada, mas possível.
- Contas de consumo e tributos, com linha de 48 dígitos, não são suportados e vão para revisão.
- A tela não tem login. Ela só aceita conexões do próprio computador (`127.0.0.1`) e não deve ser publicada assim.

## Documentos fictícios

Nenhum documento é real. Um script cria os recibos e o gabarito, que traz os campos corretos e a decisão esperada. Na raiz do projeto:

```powershell
backend\.venv\Scripts\python -m avaliacao.gerador
```

| Conjunto | Recibos | Uso |
|---|---|---|
| `avaliacao/ajuste` | 5 | melhorar o prompt |
| `avaliacao/teste` | 15 | teste final, sem ajustar o prompt olhando para eles |

Os boletos vão completar os conjuntos: 10 documentos para ajuste e 30 para teste.

- **Casos difíceis:** foto torta, baixa qualidade, campo ausente, valor divergente e um texto que manda o sistema aprovar o documento.
- **Conjuntos separados:** o teste não repete emitentes do ajuste e tem dois layouts que só aparecem nele.
- **Resultado repetível:** rodar o script de novo gera os mesmos documentos.
- **Números inventados:** CPFs e CNPJs são sorteados e passam na conta dos dígitos. Um CPF pode coincidir com um número existente, mas não tem relação com ele. Os CNPJs usam filial 9000 em diante para diminuir essa chance.
- **Simulação:** as fotos e digitalizações são efeitos aplicados por código. Não há letra manuscrita, amassado ou reflexo, comuns em recibos reais.

## Fontes das regras

Consultadas em 19/12/2026.

| Regra | Fonte |
|---|---|
| Cálculo do CNPJ alfanumérico | [Receita Federal: manual de cálculo do DV](https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/documentos-tecnicos/cnpj/manual-dv-cnpj.pdf) |
| Formato do CNPJ alfanumérico | [Receita Federal: perguntas e respostas](https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/perguntas-e-respostas/cnpj/cnpj-alfanumerico.pdf) |
| Cálculo do CPF e do CNPJ numérico | [Receita Federal: NE CIEF/CSAR nº 17/1991](https://normas.receita.fazenda.gov.br/sijut2consulta/link.action?idAto=20158&visao=anotado). A norma foi revogada; é usada aqui pelo exemplo do cálculo. |
| Código de barras, linha digitável e fator `0000` | [Banco Central: Carta-Circular nº 2.926/2000](https://www.bcb.gov.br/pre/normativos/c_circ/2000/pdf/c_circ_2926_v1_O.pdf) |
| Módulo 10 e reinício do fator em 22/02/2025 | [Santander: manual de código de barras, abril de 2025](https://cms.santander.com.br/sites/WPS/documentos/arq-cobranca-barras-port-jul22/25-05-06_134319_codigo-de+barras-santander-abril-2025-v36-ptbr.pdf). Não foi encontrado o comunicado público da FEBRABAN. |
| Código de banco inexistente (999) | [Banco Central: participantes do STR](https://www.bcb.gov.br/content/estabilidadefinanceira/str1/ParticipantesSTR.csv) |

Os testes usam os exemplos calculados nesses documentos. Os demais dados são fictícios.

## Fontes sobre o Gemini

Consultadas em 20/12/2026.

| Assunto | Fonte |
|---|---|
| Preços e uso dos dados no plano gratuito | [Google AI Studio: preços](https://aistudio.google.com/docs/pricing) |
| Envio de PDF | [Google AI Studio: documentos](https://aistudio.google.com/docs/document-processing) |
| Formato fixo de resposta | [Google AI Studio: saída estruturada](https://aistudio.google.com/docs/structured-output) |
| Limites de uso | [Google AI Studio: limites](https://aistudio.google.com/docs/rate-limits) |
| Termos do plano gratuito | [Google AI Studio: termos](https://aistudio.google.com/docs/terms) |
