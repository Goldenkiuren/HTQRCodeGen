# HTQRCodeGen

*[Read in English](README.md)*

[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![QR: segno + zxing-cpp](https://img.shields.io/badge/QR-segno%20%2B%20zxing--cpp-2E3440)](#como-funciona)
[![Licença: MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-blue)](LICENSE)

**O HTQRCodeGen coloca uma imagem dentro de um QR code que continua sendo lido, e confere se a leitura funciona antes de você salvar.**

![O HTQRCodeGen em uso: uma foto e uma URL viram um QR code preto e branco, o brilho é ajustado, ele passa para colorido, os pontos ficam fracos demais e a verificação fica vermelha, depois a janela troca para português e uma segunda foto ganha um código com correção de erros Baixa](assets/demo.gif)

<sub>Uma sessão real com o app, capturada quadro a quadro, com a duração dos quadros ajustada para facilitar a visualização, sem nada simulado. Fotos: NASA (domínio público) e Rachel Michetti / Pikolo Espresso Bar (CC0).</sub>

Cada módulo do QR code é dividido numa grade de 3 × 3. O centro carrega os dados e os outros oito
mostram a imagem, então o código parece uma impressão em meio-tom. O preenchimento não usado do
código é escolhido para que os dados concordem com a imagem onde for possível, e no modo colorido
cada ponto mantém a cor da imagem, escurecido ou clareado só o quanto uma câmera precisa. Uma
janela de desktop mostra uma prévia ao vivo, diz se o código é lido e quanto desfoque ele aguenta,
e funciona em inglês ou português.

Criado originalmente em 2024 por Tiago Vier Preto, que escreveu o código original, num projeto com
Augusto Mattei Grohmann. Refeito em 2026 por Augusto Mattei Grohmann.

## Exemplos

Os dois códigos de cada linha codificam a URL deste repositório. Aponte a câmera do celular.

![Uma foto de astronauta e uma foto de xícara de café, cada uma com o seu QR code preto e branco e colorido](assets/examples.png)

## Resultados

Medido com [tools/compare.py](tools/compare.py) nas 11 imagens de [samples/](samples) (6 fotos, 5
logos), codificando `https://example.com/htqrcodegen` no nível de correção de erros H. Cada código
é decodificado com o zxing-cpp como está e sobre uma margem branca, e depois desfocado passo a
passo (depois de redimensionado para 400 px, com compressão JPEG) até deixar de ser decodificado.

| | Versão de 2024 | Agora |
| :--- | :---: | :---: |
| Códigos que decodificam | 22/22 | 22/22 |
| Tamanho da saída | 246 px | 492 px |
| Desfoque aguentado, preto e branco | 1,36 px | **1,45 px** |
| Desfoque aguentado, colorido | **1,91 px** | 1,55 px (padrão) · 1,91 px (força dos pontos 40) |

- **Mais nítido e na proporção certa.** A imagem agora ganha um pixel por pixel de saída (o dobro
  da resolução antiga), imagens não quadradas são cortadas em vez de esticadas, e logos
  transparentes ficam sobre branco.
- **Menos pontos brigando com a imagem.** Escolher o preenchimento reduz a parte dos pontos de
  dados que discordam da imagem de 49% para 42% dos módulos no nível H, com a mesma tolerância a
  desfoque, e mais nos níveis mais baixos (32% no M, 26% no L).
- **Pontos coloridos mais suaves, de propósito.** Os pontos coloridos padrão mudam as cores da
  imagem cerca de um terço menos que pontos pretos e brancos simples, e ainda aguentam um pouco
  mais de desfoque que o modo preto e branco. O controle "Força dos pontos" troca suavidade por
  robustez.
- **Os dados são exatos.** Todas as 56 idas e voltas testadas (7 tipos de texto, de dígitos a
  emojis, em 4 níveis nos dois modos) decodificam exatamente o que foi codificado, e danos
  aleatórios quebram os códigos otimizados no mesmo ponto que os padrão. A correção de erros continua intacta.

### Comparado com outras ferramentas

Mesmas imagens, nível H, versão 6:

| | Texto exato | Desfoque, preto e branco | Desfoque, colorido |
| :--- | :---: | :---: | :---: |
| **HTQRCodeGen** | 11/11 | 1,45 px | 1,55 px (1,91 com força dos pontos 40) |
| [pyqart](https://github.com/7sDream/pyqart) 0.1.0 (QArt + meio-tom) | 0/11 | 1,27 px | 1,86 px |
| [amzqr](https://pypi.org/project/amzqr) 0.1.0 (imagem atrás do código) | 11/11 | 1,50 px | 1,91 px |

O pyqart também escolhe bits livres para combinar com a imagem, mas os tira de dígitos acrescentados
à URL depois de um `#`, então os códigos dele decodificam algo como `https://example.com/htqrcodegen#6138...`.
O amzqr não adapta o código à imagem, e o modo preto e branco dele faz um pontilhado fino da imagem.

## Como funciona

```mermaid
flowchart LR
    A[Imagem] --> B["Corte em quadrado<br/>12 px por módulo"]
    B --> C["Preto e branco: limiar<br/>Colorido: mantém as cores"]
    T[Texto ou URL] --> Q["QR code (segno)<br/>versão 6 ou maior"]
    C --> P["Resolve os bits de preenchimento<br/>para combinar com a imagem"]
    Q --> P
    P --> D["Ponto de dados no<br/>centro de cada módulo"]
    C --> D
    D --> S["Verificação de leitura<br/>zxing-cpp + teste de desfoque"]
```

1. **Módulos em meio-tom.** Cada módulo é desenhado como 3 × 3 submódulos. O do centro carrega o
   bit de dados e o resto mostra a imagem. Os padrões de localização, de sincronização e de
   alinhamento são desenhados inteiros, para que os leitores ainda consigam achar e orientar o
   código. A versão 6 (41 × 41 módulos) é a menor usada, para que as imagens mantenham os
   detalhes, e textos mais longos ganham uma versão maior.
2. **Preenchimento que combina com a imagem.** Um QR code tem espaço para um número fixo de
   palavras de dados. Depois que a mensagem termina, o resto é preenchimento que os decodificadores
   ignoram. Cada módulo do código pronto é uma combinação linear (XOR) dos bits da mensagem,
   incluindo a correção de erros, então os bits de preenchimento podem ser resolvidos, por
   eliminação gaussiana em GF(2), para dar a módulos escolhidos as cores escolhidas. Os módulos
   onde um ponto errado ficaria mais visível, nas áreas lisas da imagem, são resolvidos primeiro,
   até os bits livres acabarem. Essa é a ideia por trás dos [QArt codes](https://research.swtch.com/qart)
   de Russ Cox. Aqui só o preenchimento muda, então o texto decodificado é exatamente o que você
   digitou.
3. **Pontos coloridos.** Uma câmera um pouco desfocada vê mais ou menos `0,3 × ponto + 0,7 × vizinhança`
   no centro de um módulo e compara isso com o brilho médio em volta. Cada ponto é escurecido ou
   clareado só o bastante para passar dessa média com uma margem, mantendo o seu matiz. Onde a
   imagem já concorda, o ponto quase não muda. Os níveis mais baixos de correção de erros reparam
   menos módulos mal lidos, então a margem padrão deles é maior:

   | Nível | L | M | Q | H |
   | :--- | :---: | :---: | :---: | :---: |
   | Força dos pontos padrão | 40 | 30 | 30 | 20 |

4. **Verificação de leitura.** Cada prévia é decodificada com o zxing-cpp e depois desfocada em
   passos até falhar. O resultado aparece como "Lê bem" (aguenta 1,5 px ou mais), "Lê, mas é
   sensível a desfoque" (1 px), "Só lê quando está nítido" ou "Não lê".

## Como começar

### Requisitos

- **Python 3.10+** com Tk, e [uv](https://github.com/astral-sh/uv) (ou pip). No Debian/Ubuntu com
  o Python do sistema, o Tk vem de `sudo apt install python3-tk`.

### Instalar e rodar

```bash
git clone https://github.com/Goldenkiuren/HTQRCodeGen.git
cd HTQRCodeGen
uv sync                 # ou: pip install -e .
uv run htqrcodegen      # acrescente --lang pt para português
```

`python main.py` também funciona a partir do repositório sem instalar, se as dependências estiverem
instaladas.

### A janela

- Clique em **Escolher imagem** e digite o texto ou a URL. A prévia se atualiza a cada mudança.
- **Correção de erros.** Níveis mais altos aguentam mais danos, e os mais baixos deixam mais
  preenchimento para combinar com a imagem.
- **Detalhe da imagem.** Fino mostra a imagem com o dobro da resolução do Normal.
- **Colorido** mantém as cores da imagem. **Margem branca** acrescenta a borda de 4 módulos que o
  padrão QR pede. Ligue quando o código for para um fundo escuro ou carregado.
- **Brilho** (preto e branco) move o corte entre preto e branco, para imagens que saem claras ou
  escuras demais. **Força dos pontos** (colorido) troca pontos mais suaves por robustez.
- **Salvar como...** grava um PNG. O seletor EN | PT troca o idioma, e por padrão ele segue o do
  sistema.

### Pelo Python

```python
from PIL import Image
from htqrcodegen import generate

code = generate(Image.open("photo.jpg"), "https://example.com", colorful=True)
code.save("qrcode.png")
```

| Opção | Padrão | |
| :--- | :--- | :--- |
| `error` | `"h"` | nível de correção de erros: `"l"`, `"m"`, `"q"` ou `"h"` |
| `colorful` | `False` | manter as cores da imagem |
| `border` | `0` | margem branca em módulos (o padrão pede 4) |
| `detail` | `4` | pixels da imagem por lado de submódulo: `1`, `2` ou `4` |
| `brightness` | `0` | só no preto e branco, de -100 a 100 |
| `tint_margin` | pelo nível | força dos pontos coloridos, 0-255 (veja a tabela acima) |
| `color_dots` | `"adaptive"` | ou `"pure"` para pontos pretos e brancos simples |
| `dither_method` | `"threshold"` | ou `"atkinson"` / `"floyd-steinberg"` para um visual mais granulado e fotográfico |
| `optimize` | `True` | `False` mantém o preenchimento padrão |
| `min_version`, `scale`, `fit` | `6`, `4`, `"crop"` | menor versão do QR, pixels de saída por submódulo, `"crop"` / `"pad"` / `"stretch"` |

`generate` lança `DataTooLongError` (um `ValueError`) quando o texto não cabe em nenhum QR code
naquele nível.

### Testes e comparações

```bash
uv run pytest                                  # cerca de 10 segundos
uv run python tools/compare.py before          # gera e avalia cada amostra
uv run python tools/compare.py after           # ...depois de uma mudança
uv run python tools/compare.py vs before after # folha lado a lado em samples/out/
```

## Estrutura do projeto

```
src/htqrcodegen/
  halftone.py   imagem + QR code -> QR code em meio-tom (generate)
  qart.py       resolve os bits de preenchimento para combinar com a imagem
  scancheck.py  teste de decodificação e de desfoque, usado pela janela e pelas comparações
  window.py     a janela de desktop (htqrcodegen)
  i18n.py       textos em inglês e português
tests/          suíte do pytest
tools/          compare.py: avalia cada amostra e monta as folhas de comparação
samples/        imagens de teste: photos/ e logos/
assets/         GIF de demonstração e exemplos para este README
```

## Limitações

- **Conferido com um decodificador e desfoque simulado.** Tudo aqui é medido com o zxing-cpp, e as
  câmeras de celular acrescentam inclinação, reflexo e luz irregular que o teste de desfoque não
  modela. Teste o código com o celular antes de imprimir.
- **Preenchimento fora do padrão.** O padrão preenche o espaço não usado com dois bytes fixos, e
  este projeto preenche com outros bits. Os decodificadores não leem além do fim da mensagem, mas
  um validador rigoroso poderia apontar isso. `optimize=False` mantém o preenchimento padrão.
- **Aparência contra robustez.** Todo ponto que discorda da imagem fica visível, e pontos mais
  suaves são lidos com menos confiabilidade. Os valores padrão são as configurações mais suaves em que
  todas as imagens de teste decodificam, não uma garantia para qualquer imagem.
- **Partes internas do segno.** `qart.py` monta os símbolos com as funções do codificador do segno,
  que não são API pública, então o segno está fixado abaixo da 1.7.
- **Só PNG.** Ainda não há saída vetorial para impressão.

## Licença

O código-fonte é distribuído sob a [Licença MIT](LICENSE). As imagens de teste têm termos próprios:

| Imagem | Fonte e licença |
|---|---|
| `samples/photos/astronaut.png` | NASA, domínio público (via [scikit-image](https://scikit-image.org/)) |
| `samples/photos/coffee.png` | Rachel Michetti, cortesia do Pikolo Espresso Bar, CC0 (via scikit-image) |
| `samples/photos/camera.png` | Lav Varshney, CC0 (via scikit-image) |
| `samples/logos/*.png` | [Simple Icons](https://simpleicons.org/), CC0. Os logos são marcas dos seus donos, incluídos só como imagens de teste |
| `samples/photos/car.png`, `cat.jpg`, `frog.png` | do repositório original de 2024 |

Bibliotecas: [segno](https://github.com/heuer/segno) (BSD 3-Clause),
[zxing-cpp](https://github.com/zxing-cpp/zxing-cpp) (Apache 2.0),
[CustomTkinter](https://github.com/TomSchimansky/CustomTkinter) (MIT),
[Pillow](https://python-pillow.org/) (MIT-CMU) e [NumPy](https://numpy.org/) (BSD 3-Clause).
