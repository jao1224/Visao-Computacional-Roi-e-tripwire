# Visão Computacional Aplicada a Monitoramento por ROI e Tripwire

## Documento técnico de referência

---

## Sumário

1. Objetivo e escopo
2. O que significa "enxergar" para uma máquina
3. Da imagem aos números: pixels, canais, resolução e normalização
4. Como a IA aprende padrões visuais
5. Classificação, detecção e segmentação
6. Detecção de objetos e a família YOLO
7. OpenCV: aquisição, manipulação, geometria e visualização
8. Rastreamento e associação: NumPy, LAP e lógica do tracker
9. Configuração e persistência
10. O fluxo completo: da câmera ao evento
11. Síntese conceitual
12. Perguntas técnicas de referência
13. Glossário
14. Referências
- Anexo A — Nota sobre o estado atual da implementação
- Anexo B — Números e fórmulas

---

# 1. Objetivo e escopo

## 1.1 O problema

Câmeras de segurança produzem vídeo continuamente, mas vídeo, por si só, não é informação operacional. Saber que uma cena foi gravada não responde às perguntas que interessam a uma aplicação de monitoramento:

- quantas pessoas estão em uma área neste momento?
- uma pessoa entrou ou saiu de uma região delimitada?
- alguém cruzou uma linha virtual em determinado sentido?
- qual é a ocupação média de um ambiente ao longo do dia?

Transformar frames em respostas para essas perguntas é o problema central deste documento. A solução envolve aquisição de vídeo, representação numérica da imagem, aprendizado de padrões visuais, detecção de objetos, associação temporal entre frames, aplicação de regras geométricas, configuração parametrizável e persistência de resultados.

## 1.2 O que o sistema faz

O sistema recebe frames de uma câmera e produz **eventos** e **métricas agregadas**. Conceitualmente, o caminho é:

```
câmera → frame → representação numérica → detecção de objetos →
associação entre frames → regra espacial (ROI ou Tripwire) →
evento/métrica → persistência
```

Duas regras espaciais são centrais:

- **ROI** (*Region of Interest*) — uma região delimitada, normalmente um polígono. Responde se um objeto está dentro ou fora e, em uma variante mais fiel, quanto da área está ocupado.
- **Tripwire** — uma linha virtual. Responde se um objeto cruzou de um lado para o outro.

## 1.3 Premissas e não-objetivos

O documento pressupõe familiaridade com programação e noções gerais de banco de dados, mas nenhum conhecimento prévio de visão computacional, álgebra linear ou aprendizado de máquina.

Não é objetivo ensinar a treinar modelos, detalhar arquiteturas camada a camada ou substituir a documentação das bibliotecas. O recorte é **arquitetural**: qual problema cada componente resolve, por que ele existe e quais são seus limites.

---

# 2. O que significa "enxergar" para uma máquina

## 2.1 Percepção humana

A percepção humana é **construtiva**. O sistema visual não recebe passivamente uma imagem: ele a interpreta usando informação que não está na retina.

- **Contexto** — a probabilidade de um objeto aparecer em determinado lugar influencia o reconhecimento.
- **Memória** — sabemos que uma cadeira continua existindo mesmo quando uma jaqueta cobre parte dela.
- **Intenção e atenção** — o que se procura muda o que se percebe.
- **Noção de física e tridimensionalidade** — sombras, perspectiva, profundidade e oclusão são resolvidas de forma quase automática.
- **Experiência prévia** — padrões já vistos são reconhecidos com pouco esforço.

O exemplo da jaqueta sobre a cadeira ilustra a **permanência do objeto**: a capacidade de manter a existência de algo mesmo quando ele não é completamente visível.

## 2.2 Processamento computacional

Um computador não interpreta a cena dessa forma. Ele recebe uma **representação numérica** da imagem e aplica modelos matemáticos que identificam padrões aprendidos durante o treinamento.

Quando o sistema informa "pessoa" com determinada pontuação de confiança, isso não significa que ele compreendeu o que é uma pessoa. Significa que os padrões numéricos encontrados são compatíveis com os exemplos rotulados usados no treinamento.

Essa distinção tem consequências práticas:

- o modelo pode acertar situações complexas e errar situações que parecem óbvias para humanos;
- o desempenho depende da semelhança entre os dados de treino e as condições reais de operação;
- mudanças de iluminação, clima, ângulo de câmera ou oclusão podem degradar o resultado;
- a confiança é uma pontuação do modelo, não um grau de entendimento.

## 2.3 Shortcut learning

Um modelo pode aprender **correlações espúrias** entre a aparência do objeto e o rótulo. Se todas as imagens de treino com "pessoa" tiverem grama ao fundo, o modelo pode associar a textura da grama à presença de pessoas. Esse fenômeno é chamado de **shortcut learning**.

A consequência é que o desempenho medido em um conjunto de teste pode não se transferir para o mundo real. Um detector treinado em imagens diurnas de rua pode falhar em um corredor com iluminação artificial, ainda que a tarefa seja "a mesma".

## 2.4 Limites da analogia

A oposição entre percepção humana e processamento computacional não deve sugerir que humanos são infalíveis. Humanos também erram: ilusões de ótica, interpretações precipitadas, fadiga, vieses e limitações atencionais produzem erros sistemáticos.

A diferença relevante não é "humano acerta, máquina erra", mas **que tipo de informação cada um usa e como cada um falha**. Disso decorre a formulação correta do que um sistema assim pode prometer: não "detecção perfeita", mas "detecção com taxa de erro conhecida, monitorada e adequada ao uso".

---

# 3. Da imagem aos números

## 3.1 Pixel

**Pixel** é a menor unidade de uma imagem digital. Em uma imagem em escala de cinza, cada pixel é representado por um número inteiro. A convenção mais comum é a de **8 bits por canal**, com 2⁸ = 256 valores possíveis:

- `0` — preto;
- `255` — branco;
- valores intermediários — tons de cinza.

O processo de converter um sinal contínuo em valores discretos é chamado de **quantização**. A escolha de 8 bits é um compromisso entre fidelidade visual e custo de armazenamento e processamento. Formatos com maior profundidade de cor existem e são usados em imageamento médico, vídeo HDR e sensores industriais, mas o padrão de câmeras de vigilância e de bibliotecas como o OpenCV é 8 bits.

## 3.2 Escala de cinza

Uma imagem em escala de cinza é uma **matriz bidimensional** de dimensões `altura × largura`. Cada posição contém um único número. A imagem inteira pode ser tratada como uma função `f(i, j) → intensidade`.

## 3.3 Canais de cor

Uma imagem colorida no modelo **RGB** é composta por três matrizes de mesmas dimensões:

- **R** — intensidade de vermelho;
- **G** — intensidade de verde;
- **B** — intensidade de azul.

Cada pixel passa a ser uma tripla `(R, G, B)`. A imagem é um **tensor tridimensional** de forma `(altura, largura, 3)`, ou três planos empilhados. É essa a estrutura devolvida por uma leitura de vídeo no OpenCV:

```python
ok, frame = cap.read()   # frame.shape == (altura, largura, 3)
```

A combinação aditiva dos três canais reproduz a maior parte das cores percebidas pelo olho humano. O modelo é uma aproximação — não representa o espectro completo —, mas é suficiente para a maioria das aplicações e é o formato nativo da maioria das câmeras e codecs.

## 3.4 Resolução e ordem de grandeza

Os números crescem rápido com a resolução:

| Grandeza | Cálculo | Resultado |
|---|---|---|
| Pixels em Full HD (1920 × 1080) | 1920 × 1080 | 2.073.600 |
| Valores por frame RGB | 2.073.600 × 3 | 6.220.800 |
| Valores por segundo a 30 fps | 6.220.800 × 30 | 186.624.000 |

O ponto relevante é a ordem de grandeza: qualquer operação executada por pixel, em um laço interpretado, multiplica esse custo por um fator de linguagem. Em Python puro, percorrer mais de seis milhões de posições por frame, trinta vezes por segundo, é inviável em tempo real.

A resolução também determina:

- o custo de inferência, já que o modelo processa uma entrada de tamanho fixo;
- a capacidade de detectar objetos pequenos ou distantes;
- a largura de banda necessária para streams de rede;
- a precisão geométrica de ROI e Tripwire, pois as coordenadas são definidas em uma resolução de referência.

## 3.5 Normalização

Antes de alimentar um modelo, os valores dos pixels costumam passar por uma etapa de **normalização**. O objetivo é colocar os dados em uma escala mais adequada ao processamento numérico.

A forma mais simples é a **min-max**, que converte o intervalo original para `[0, 1]`:

```
x_norm = (x − min) / (max − min)
```

Com `min = 0` e `max = 255`, cada valor passa a ser `x / 255`. Outra forma comum é a **padronização**, que subtrai a média e divide pelo desvio padrão, frequentemente com valores calculados sobre um dataset de referência:

```
x_norm = (x − média) / desvio
```

A escolha depende do modelo e do pipeline. Modelos pré-treinados costumam documentar exatamente qual transformação esperam; usar a transformação errada degrada a inferência sem gerar erro explícito. Em muitos frameworks, essa etapa é feita internamente, mas o princípio permanece: **a imagem precisa ser preparada antes de ser interpretada**.

## 3.6 Vetorização

Para lidar com o volume de dados, a pilha numérica trabalha com **operações vetorizadas**: a operação é escrita como se fosse aplicada ao conjunto inteiro, e a execução é delegada a rotinas compiladas que percorrem os dados de forma contígua e paralelizável.

É o primeiro princípio de engenharia do sistema: **eficiência matricial**. Toda a arquitetura é desenhada para que os dados permaneçam em blocos contíguos e as operações sejam aplicadas em lote.

## 3.7 Espaços de cor e ordem dos canais

O OpenCV lê imagens no formato **BGR** — azul, verde e vermelho —, não RGB. A ordem é uma herança histórica da biblioteca e uma fonte frequente de bugs: quem exibe ou processa os canais assumindo RGB vê cores trocadas.

A conversão é explícita:

```python
rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
```

Outros espaços de cor (HSV, LAB, escala de cinza) são usados para tarefas específicas: HSV facilita segmentação por cor, escala de cinza reduz custo quando a cor não é informativa, LAB aproxima a percepção humana de diferença de cor.

---

# 4. Como a IA aprende padrões visuais

## 4.1 Redes Neurais Convolucionais

A **Rede Neural Convolucional** (CNN) é uma arquitetura especializada em dados organizados em grades, como imagens. Ela aprende representações visuais a partir de exemplos, em vez de receber uma lista fixa de regras sobre como cada objeto se parece.

## 4.2 Kernels e convolução

O elemento central é o **kernel** (ou filtro): uma pequena matriz de pesos, tipicamente 3 × 3 ou 5 × 5.

A operação de **convolução** desliza o kernel sobre a imagem. Em cada posição, calcula o produto interno entre os pesos e os pixels cobertos, gravando o resultado em um **mapa de características**:

```
saída[i, j] = Σ_u Σ_v entrada[i + u, j + v] · kernel[u, v]
```

Dois parâmetros controlam o deslizamento:

- **stride** — o passo do deslocamento. Stride 1 mantém as dimensões; stride 2 reduz pela metade.
- **padding** — o preenchimento das bordas, que permite controlar a redução de dimensão.

### Exemplo numérico

Considere um kernel vertical que detecta transições de intensidade:

```
K = [[-1, 0, 1],
     [-1, 0, 1],
     [-1, 0, 1]]
```

Aplicado a uma região uniforme:

```
[[10, 10, 10],
 [10, 10, 10],
 [10, 10, 10]]
```

o resultado é `0` — não há transição.

Aplicado a uma região com metade escura e metade clara:

```
[[ 10,  10, 200],
 [ 10,  10, 200],
 [ 10,  10, 200]]
```

o resultado é `3 × (200 − 10) = 570` — a transição é realçada.

O ponto fundamental é que **os pesos do kernel são aprendidos**, não programados. Um kernel que responde a bordas verticais emerge do treinamento; ninguém escreveu a matriz acima manualmente em um modelo profundo.

## 4.3 Hierarquia de características

Empilhando camadas convolucionais, a rede constrói uma hierarquia:

| Nível | O que costuma ser detectado |
|---|---|
| Primeiras camadas | Bordas, linhas, mudanças de iluminação |
| Camadas intermediárias | Formas, curvas, texturas |
| Camadas profundas | Partes de objetos (rodas, olhos, pernas) |
| Camadas finais | Objetos completos e classes |

Cada camada opera sobre a saída da anterior, de modo que combinações de características simples produzem características mais complexas. É a mesma lógica da organização em camadas do córtex visual, mas implementada em matrizes e funções diferenciáveis.

## 4.4 Treinamento supervisionado

O treinamento de uma CNN segue um ciclo:

1. **Inicialização** — os pesos começam com valores aleatórios.
2. **Propagação direta** — uma imagem é apresentada e a rede produz uma saída.
3. **Cálculo do erro** — a saída é comparada ao rótulo correto por uma **função de perda**.
4. **Retropropagação** — calcula-se o gradiente da perda em relação a cada peso.
5. **Atualização** — os pesos são ajustados na direção que reduz a perda.
6. **Repetição** — o ciclo é repetido por milhares ou milhões de imagens.

Em tarefas de detecção, os rótulos incluem não apenas a classe do objeto, mas também sua posição na imagem. Isso aumenta o custo de anotação: é preciso desenhar caixas delimitadoras em cada objeto de cada imagem.

## 4.5 Datasets e custo de rotulagem

O desempenho de qualquer modelo depende dos dados. Três conceitos são relevantes:

- **Dataset** — conjunto de imagens e rótulos usado para treinar e avaliar.
- **Divisão treino/validação/teste** — separação que permite medir generalização em vez de memorização.
- **Distribuição** — as características estatísticas dos dados. Se o conjunto de teste tem distribuição diferente do de treino, o desempenho cai.

O **COCO** (*Common Objects in Context*) é um dataset público com 80 categorias de objetos, amplamente usado para treinar e comparar detectores. Ele é **um exemplo** de base pública; não é necessariamente o dataset usado para treinar um modelo específico. No sistema descrito neste documento, o detector de corpo é treinado com o **CrowdHuman**, voltado a pessoas em multidões.

O custo escondido de qualquer modelo é o **custo de rotulagem**. Anotar caixas em milhares de imagens é trabalho humano intensivo. Isso explica por que modelos pré-treinados são tão usados: eles transferem características aprendidas em grandes datasets para tarefas específicas, reduzindo a quantidade de dados necessária.

## 4.6 Generalização e overfitting

Dois modos de falha são importantes:

- **Underfitting** — o modelo é simples demais ou treinou pouco e não captura os padrões dos dados.
- **Overfitting** — o modelo memoriza os dados de treino e perde capacidade de generalizar.

As técnicas de mitigação incluem aumento de dados, regularização, *dropout*, parada antecipada e validação cruzada. O ponto para a audiência de arquitetura é que **um modelo que acerta no treino não é necessariamente um modelo que acerta em produção**.

## 4.7 Evolução histórica

A área passou por mudanças importantes:

- **Antes do deep learning**, muitos sistemas dependiam de características definidas manualmente — detectores de borda, descritores de textura, regras geométricas. O engenheiro decidia o que era relevante.
- **A partir de 2012**, com a **AlexNet** (Krizhevsky, Sutskever e Hinton) na competição ImageNet, redes profundas passaram a superar abordagens manuais em reconhecimento de imagem. A combinação de GPUs, grandes datasets e redes mais profundas mudou o paradigma.
- **Arquiteturas posteriores** (VGG, ResNet, Inception) aprofundaram as redes e melhoraram o treinamento.
- **A partir de 2020**, os **Vision Transformers** (ViT) passaram a aplicar mecanismos de atenção a imagens, dividindo-as em patches. Em alguns cenários, competem ou superam CNNs; em outros, as CNNs continuam mais eficientes.

Não é necessário dominar todas essas arquiteturas. O ponto é que os modelos **aprendem representações a partir de dados e treinamento** — não recebem uma lista fixa de regras sobre como cada objeto se parece.

---

# 5. Classificação, detecção e segmentação

## 5.1 As três tarefas

### Classificação

Recebe uma imagem e devolve uma classe (ou uma distribuição de probabilidade sobre classes). Responde: **"o que aparece nesta imagem?"**

- Saída: um rótulo por imagem.
- Não informa onde o objeto está.
- Exemplo: "esta imagem contém um cachorro".

### Detecção

Recebe uma imagem e devolve uma lista de objetos, cada um com:

- **classe** — o tipo do objeto;
- **bounding box** — as coordenadas do retângulo que o delimita;
- **confiança** — a pontuação associada.

Responde: **"o que aparece e onde está?"**

### Segmentação

Recebe uma imagem e devolve uma **máscara**: uma classificação por pixel. Responde: **"o que aparece, onde está e qual é o contorno exato?"**

Há duas variantes comuns:

- **Segmentação semântica** — cada pixel recebe uma classe, sem distinguir instâncias.
- **Segmentação de instâncias** — cada objeto recebe uma máscara própria, distinguindo uma pessoa de outra.

## 5.2 Escolha da tarefa

A escolha depende da pergunta que o sistema precisa responder:

| Pergunta do sistema | Tarefa suficiente |
|---|---|
| "Existe uma pessoa nesta imagem?" | Classificação |
| "Onde está cada pessoa?" | Detecção |
| "Qual é o contorno exato de cada pessoa?" | Segmentação |

Para ROI e Tripwire, as perguntas são espaciais e de baixa granularidade: "está dentro da região?" e "cruzou a linha?". A posição aproximada do objeto é suficiente; o contorno exato não altera a resposta na maioria dos casos. Por isso a arquitetura usa **detecção**, não segmentação.

## 5.3 Bounding box

A caixa delimitadora é expressa em coordenadas de pixel. Dois formatos são comuns:

- `xyxy` — `(x1, y1, x2, y2)`, os cantos superior-esquerdo e inferior-direito;
- `xywh` — `(x, y, largura, altura)`.

O formato `xyxy` é o mais direto para cálculos geométricos e é o usado internamente pelo Ultralytics.

Além das coordenadas, a caixa tem uma **classe** e uma **confiança**. A confiança é um limiar operacional: reduzir o limiar aceita mais detecções (mais recall, mais falsos positivos); aumentá-lo aceita menos (mais precisão, mais falsos negativos).

## 5.4 Ponto de referência

Para aplicar regras espaciais, é preciso escolher um ponto de referência dentro da caixa. Duas escolhas são comuns:

- **centroide** — o centro geométrico `((x1 + x2) / 2, (y1 + y2) / 2)`;
- **centro-inferior** — `((x1 + x2) / 2, y2)`, que aproxima o ponto de contato da pessoa com o chão.

O centro-inferior é mais estável para regras de cruzamento e de presença em áreas delimitadas, porque o topo da caixa pode estar acima de uma linha mesmo quando a pessoa ainda não a cruzou. O centroide, por sua vez, é útil para calcular deslocamentos e distâncias.

---

# 6. Detecção de objetos e a família YOLO

## 6.1 Arquiteturas de dois estágios: Faster R-CNN

O **Faster R-CNN** (Ren et al., 2015) opera em duas etapas:

1. Uma **Region Proposal Network** propõe regiões candidatas que podem conter objetos.
2. Um classificador e um regressor avaliam cada região, refinando a caixa e atribuindo a classe.

A vantagem é a possibilidade de alta precisão, dependendo da configuração e do treino. A desvantagem é o custo: duas etapas, mais operações e maior latência.

## 6.2 Estágio único: YOLO

**YOLO** (*You Only Look Once*, Redmon et al., 2016) reformula a detecção como um único problema de regressão: a rede olha a imagem uma vez e prevê, em uma só passada, caixas e classes.

A vantagem é a eficiência e a baixa latência. A desvantagem histórica era a dificuldade com objetos pequenos e aglomerados, mitigada ao longo das versões.

A comparação correta não é "YOLO é melhor". É que, para **vídeo ao vivo**, latência baixa pesa mais do que ganhos marginais de precisão, e detectores de estágio único costumam ser a escolha mais adequada.

## 6.3 NMS — Non-Maximum Suppression

Um detector pode produzir várias caixas sobrepostas para o mesmo objeto. O **NMS** resolve isso:

1. Ordena as caixas por confiança.
2. Mantém a de maior confiança.
3. Elimina as caixas cuja sobreposição (IoU) com a mantida excede um limiar.
4. Repete para as caixas restantes.

O NMS funciona, mas é uma etapa adicional, geralmente executada em CPU, e adiciona latência proporcional ao número de caixas candidatas. Em cenas densas, o número de candidatas cresce e o custo também.

## 6.4 Métricas de avaliação

### IoU — Intersection over Union

Mede a sobreposição entre duas caixas:

```
IoU = área(interseção) / área(união)
```

Varia de 0 (sem sobreposição) a 1 (caixas idênticas). É usado na avaliação de detectores, no NMS e na associação de rastreamento.

### Precisão

Entre as detecções que o modelo afirmou, quantas estavam corretas:

```
Precisão = verdadeiros positivos / (verdadeiros positivos + falsos positivos)
```

### Recall

Entre os objetos que existiam, quantos o modelo encontrou:

```
Recall = verdadeiros positivos / (verdadeiros positivos + falsos negativos)
```

### mAP — mean Average Precision

Para cada classe, calcula-se a **curva precisão × recall** variando o limiar de confiança. A área sob essa curva é a **Average Precision** (AP) da classe. O **mAP** é a média das APs entre as classes.

O valor depende de:

- limiar de IoU usado para considerar uma detecção correta (0,5 é comum; 0,5:0,95 é mais rigoroso);
- conjunto de avaliação;
- resolução de entrada;
- versão do modelo e da biblioteca.

Por isso, mAP **não é comparável entre experimentos diferentes sem cuidado**.

### O compromisso precisão × recall

Há um equilíbrio:

- **sistema muito sensível** — encontra mais objetos, mas gera mais falsos positivos;
- **sistema muito conservador** — reduz falsos alarmes, mas deixa objetos passarem.

O limiar de confiança é escolhido em função do custo do erro. Em um sistema de contagem, um falso positivo infla o número; em um sistema de segurança, um falso negativo pode ser mais grave.

## 6.5 Versões da família YOLO

### YOLOv8

O **YOLOv8**, da Ultralytics, é uma base madura:

- documentação ampla e API estável;
- treino, validação e inferência simplificados;
- exportação para ONNX e TensorRT;
- uso de NMS no pós-processamento.

Sua maturidade é um argumento de engenharia: menos tempo em integração e mais previsibilidade operacional.

### YOLOv10

O **YOLOv10** (Wang et al., 2024) introduz:

- **treinamento end-to-end** com atribuição de rótulos duplos;
- **inferência sem NMS**, reduzindo etapas de pós-processamento.

A ideia é que a própria rede aprenda a emitir uma caixa por objeto.

### YOLO26

O **YOLO26**, também da Ultralytics, é uma **linhagem distinta**, não uma continuação direta do v10. Seu foco é eficiência e inferência end-to-end. Cada família tem mudanças arquiteturais próprias, e a numeração não implica uma sequência linear de melhorias.

## 6.6 Por que benchmarks não são universais

Os números de FPS e mAP que aparecem em comparativos dependem de:

- variante do modelo (nano, small, medium, large, extra-large);
- hardware (GPU, CPU, memória);
- resolução de entrada;
- dataset de avaliação;
- tamanho do lote;
- formato de exportação (PyTorch, ONNX, TensorRT, OpenVINO);
- versão da biblioteca e do ambiente.

Um benchmark só vale para o cenário exato em que foi medido. A recomendação correta é reproduzi-lo no hardware e nos dados do projeto.

## 6.7 Critérios de escolha

Em produção, os critérios que costumam pesar mais são:

1. **precisão** no conjunto de validação do domínio real;
2. **velocidade** e latência medidas no hardware disponível;
3. **custo de hardware** necessário para sustentar a taxa de frames;
4. **compatibilidade** com o código e os pesos existentes;
5. **maturidade** do ecossistema e estabilidade da API;
6. **facilidade de exportação** para o formato de deploy;
7. **custo de manutenção** e de atualização.

"Ser a versão mais nova" é apenas um critério, e raramente o mais importante. Um modelo pode ser muito preciso e lento demais para o cenário; outro pode ser rápido e perder desempenho em situações difíceis. A escolha é um equilíbrio entre precisão, velocidade e custo.

---

# 7. OpenCV: aquisição, manipulação, geometria e visualização

## 7.1 Papel na arquitetura

O **OpenCV** (*Open Source Computer Vision Library*) é uma biblioteca de visão computacional e processamento de imagem. Na arquitetura, ele cumpre quatro funções:

1. **captura** de vídeo;
2. **manipulação** de imagens;
3. **geometria** — definição e teste de regiões e linhas;
4. **visualização** — desenho de resultados sobre o frame.

Ele não faz detecção de objetos. A detecção é responsabilidade do modelo. O OpenCV é a camada que conecta o mundo físico ao mundo matricial e que devolve o resultado ao mundo visual.

## 7.2 Captura

A classe `cv2.VideoCapture` abstrai diferentes fontes:

- webcam local (índice `0`, `1`, ...);
- arquivo de vídeo (`.mp4`, `.avi`, ...);
- stream de rede (URL RTSP);
- sequência de imagens.

Cada chamada a `read()` devolve um booleano de sucesso e o frame como matriz NumPy de forma `(altura, largura, 3)`.

```python
cap = cv2.VideoCapture(0)
ok, frame = cap.read()
if not ok:
    # fonte encerrada ou indisponível
    ...
```

A verificação do booleano é obrigatória. Streams RTSP podem cair, arquivos podem terminar e webcams podem ser desconectadas. Ignorar o retorno leva a erros silenciosos.

## 7.3 Manipulação

As operações mais comuns são:

- **redimensionamento** (`cv2.resize`) — o modelo espera uma entrada de tamanho fixo;
- **recorte** (*crop*) — extrair uma sub-região;
- **conversão de cor** (`cv2.cvtColor`) — entre BGR, RGB, escala de cinza, HSV, LAB;
- **filtros e máscaras** — suavização, detecção de bordas, limiarização.

## 7.4 Geometria: ROI

Uma **ROI** é uma região delimitada, normalmente um polígono. A pergunta que ela responde é:

> **"Este ponto está dentro ou fora da região?"**

A ROI é representada por uma lista de vértices em coordenadas de pixel e desenhada com `cv2.polylines`. O teste de ponto usa `cv2.pointPolygonTest`, que devolve positivo para dentro, zero para a borda e negativo para fora.

O polígono pode ser não convexo, o que permite ajustar a região a formatos reais de ambiente. A área pode ser calculada pela **fórmula do laço** (*shoelace*):

```
Área = |Σ (x_i · y_{i+1} − x_{i+1} · y_i)| / 2
```

### Presença e ocupação

Há duas formas de medir uma ROI:

1. **Teste de ponto** — verifica se o centroide (ou outro ponto de referência) está dentro do polígono. É simples e barato, mas depende da escolha do ponto e não mede quanto da área está coberto.
2. **Interseção de área** — constrói uma máscara binária da ROI, uma máscara das pessoas e calcula:

```
Interseção = Área(Pessoas) ∩ Área(ROI)
percentual_ocupado = 100 × área(Interseção) / área(ROI)
```

A interseção é mais fiel para medir **ocupação** (quanto da área está tomada), não apenas **presença** (há alguém dentro). Na implementação em uso, as máscaras são construídas com `cv2.fillPoly` e `cv2.rectangle` e combinadas com `np.logical_and`. Para reduzir o efeito da caixa inteira, a máscara da pessoa usa o terço inferior da bounding box — a região de apoio no chão.

## 7.5 Geometria: Tripwire

Um **Tripwire** é uma linha virtual. A pergunta que ele responde é:

> **"Este objeto cruzou de um lado para o outro?"**

Geometricamente, a linha divide o plano em dois semiplanos. Para determinar de que lado está um ponto, usa-se o sinal do produto vetorial:

```
lado(P) = (x2 − x1) · (Py − y1) − (y2 − y1) · (Px − x1)
```

- `lado(P) > 0` — um semiplano;
- `lado(P) < 0` — o outro;
- `lado(P) = 0` — o ponto está sobre a linha.

O ponto de referência mais estável é o **centro-inferior** da caixa (`(x1 + x2) / 2, y2`), que aproxima o contato da pessoa com o chão.

O cruzamento é detectado quando o sinal muda entre dois frames consecutivos para o mesmo objeto rastreado. Dois refinamentos são necessários:

- **debounce** — o track precisa ter sido visto por alguns frames antes de gerar evento, evitando contagem de detecções instáveis;
- **histerese** — a distância à linha precisa exceder uma margem para confirmar a travessia, evitando oscilações de um objeto parado sobre a linha.

Ambos dependem de identidade estável — daí a dependência do rastreamento.

## 7.6 ROI e Tripwire são regras diferentes

| Regra | Objeto geométrico | Pergunta | Resultado |
|---|---|---|---|
| **ROI** | Polígono (área) | Está dentro? | Presença/ocupação |
| **Tripwire** | Linha (ou segmento) | Cruzou? | Passagem em um sentido |

Uma ROI gera uma métrica contínua (quantas pessoas estão dentro agora, qual percentual da área está ocupado). Um Tripwire gera um evento discreto (uma passagem). As duas regras podem coexistir.

## 7.7 Visualização

O desenho sobre o frame serve a dois propósitos: **depuração** (verificar se a geometria está correta) e **comunicação** (mostrar o resultado a pessoas não técnicas).

```python
cv2.line(frame, p1, p2, (0, 0, 255), 3)            # tripwire, em BGR
cv2.polylines(frame, [roi], True, (255, 0, 0), 2)  # ROI fechada
cv2.rectangle(frame, (x1, y1), (x2, y2), cor, 2)   # bounding box
cv2.putText(frame, "ID 01", (x, y), fonte, 1, cor) # identificador
```

As cores são passadas em BGR: `(0, 0, 255)` é vermelho, `(255, 0, 0)` é azul.

## 7.8 Headless

Em servidores e contêineres não há monitor, servidor gráfico nem X11. A variante `opencv-python-headless` remove as dependências de interface gráfica e reduz o tamanho da imagem do contêiner. É a escolha típica para deploy de aplicações que só processam vídeo em segundo plano.

---

# 8. Rastreamento e associação: NumPy, LAP e lógica do tracker

## 8.1 Detecção não é rastreamento

O detector responde a uma pergunta **por frame**:

> "Há uma pessoa nesta imagem? Onde?"

Ele não responde a uma pergunta **entre frames**:

> "Esta pessoa é a mesma que estava na imagem anterior?"

Sem essa segunda resposta, não é possível contar passagens sem duplicar. Se o sistema contasse uma ocorrência por detecção, uma pessoa parada por dez segundos seria contada trinta vezes, a 3 fps.

O rastreamento mantém uma **identidade** ao longo do tempo. Essa identidade é um **ID efêmero**: existe apenas em memória, durante o processamento, e não é persistida.

## 8.2 O problema da associação

A cada frame, o rastreador precisa associar duas listas:

- **tracks** — objetos já conhecidos, com ID e posição anterior;
- **detecções** — objetos encontrados no frame atual, sem ID.

A decisão é um emparelhamento um-para-um: cada track recebe no máximo uma detecção, e cada detecção é atribuída a no máximo um track. O objetivo é escolher o conjunto de pares que minimiza o custo total.

## 8.3 NumPy

**NumPy** é a biblioteca de arrays do Python. Na arquitetura, ela tem dois papéis:

1. **estrutura de dados** — frames, caixas, centroides e matrizes são arrays;
2. **operações vetorizadas** — cálculos aplicados ao conjunto inteiro, executados em código compilado.

No rastreamento, o NumPy é usado para:

- extrair centroides das caixas;
- calcular distâncias entre posições;
- calcular IoU entre caixas;
- montar a **matriz de custos** que alimenta a associação.

Centroide e distância:

```
cx = (x1 + x2) / 2
cy = (y1 + y2) / 2
d = √((cx_d − cx_t)² + (cy_d − cy_t)²)
```

Com NumPy, essas operações são escritas sobre arrays inteiros, sem laços explícitos em Python.

## 8.4 Matriz de custos

O custo pode combinar várias medidas:

- **distância entre centroides** — quanto mais longe, maior o custo;
- **IoU entre caixas** — quanto menor a sobreposição, maior o custo;
- **similaridade de aparência** — em rastreadores que usam embeddings (não é o caso deste sistema, por restrição de privacidade);
- **consistência de movimento** — proximidade com a posição prevista por um filtro.

Um rastreador típico normaliza e combina essas medidas em um único escalar por par. A qualidade da matriz de custo determina, em grande parte, a qualidade da associação.

## 8.5 LAP

O **Linear Assignment Problem** (Problema de Atribuição Linear) é um problema clássico de otimização combinatória:

- dado um conjunto de `n` agentes e um conjunto de `m` tarefas;
- dado um custo `c[i][j]` para atribuir o agente `i` à tarefa `j`;
- encontre uma atribuição um-para-um que minimize o custo total.

No rastreamento, os agentes são os tracks e as tarefas são as detecções. O custo mede quão improvável é que aquela detecção pertença àquele track.

## 8.6 Algoritmo Húngaro

O **algoritmo Húngaro**, proposto por Harold Kuhn em 1955, é um dos métodos que resolvem o LAP em tempo polinomial.

A distinção conceitual é importante:

- **LAP** é o **problema** — a pergunta de otimização;
- **Húngaro** é um **algoritmo** — um procedimento que responde à pergunta.

Existem outros algoritmos para o mesmo problema. Dizer "LAP é o algoritmo Húngaro" é impreciso; dizer "o LAP pode ser resolvido pelo algoritmo Húngaro" é correto.

## 8.7 Exemplo numérico

Suponha três tracks (`T1`, `T2`, `T3`) e três detecções (`D1`, `D2`, `D3`), com a matriz de custos (quanto menor, melhor):

| | D1 | D2 | D3 |
|---|---|---|---|
| **T1** | 4 | 1 | 6 |
| **T2** | 2 | 5 | 3 |
| **T3** | 7 | 2 | 8 |

A estratégia ingênua escolhe, linha a linha, o menor custo disponível:

- `T1→D2` (1);
- `T2→D1` (2);
- `T3→D3` (8, porque `D2` já foi usado).

Custo total: 1 + 2 + 8 = **11**.

A solução ótima global é:

- `T1→D1` (4);
- `T2→D3` (3);
- `T3→D2` (2).

Custo total: 4 + 3 + 2 = **9**.

O exemplo mostra que a escolha localmente melhor em uma linha pode impedir uma combinação globalmente melhor. Para três tracks existem 3! = 6 atribuições possíveis, todas enumeráveis. Para 50 tracks, seriam 50! combinações — inviável por força bruta. O algoritmo Húngaro encontra o ótimo em tempo polinomial.

## 8.8 Ciclo de vida de um track

A associação é apenas uma parte. O tracker também decide:

- **criação** — uma detecção sem track correspondente inicia um novo track;
- **confirmação** — um track novo só é válido após `N` associações consecutivas;
- **perda** — um track sem detecção por alguns frames entra em estado "perdido";
- **remoção** — após `M` frames sem detecção, é descartado;
- **recuperação** — um track perdido pode ser reassociado se reaparecer dentro da janela de tolerância.

Esses parâmetros controlam o compromisso entre estabilidade e responsividade. Valores altos toleram oclusões, mas atrasam a remoção de tracks obsoletos.

## 8.9 ByteTrack

O rastreamento pode ser delegado ao **ByteTrack**, disponível no Ultralytics e dependente da biblioteca `lap`. Sua característica distintiva é usar **duas etapas de associação**:

1. Associa detecções de alta confiança aos tracks existentes.
2. Associa detecções de baixa confiança aos tracks que ficaram sem par na primeira etapa.

A intuição é que detecções de baixa confiança frequentemente correspondem a objetos parcialmente ocluídos, que ainda são o mesmo objeto. Descartá-las perderia continuidade; usá-las na primeira etapa contaminaria a associação. A segunda etapa recupera parte delas sem comprometer a primeira.

## 8.10 Limitações

O rastreamento não é infalível. Os modos de falha mais comuns são:

- **ID switch** — dois objetos trocam de identidade quando se cruzam ou se aproximam;
- **perda por oclusão prolongada** — o objeto fica oculto tempo suficiente para o track ser removido;
- **fragmentação** — um objeto é tratado como dois tracks diferentes;
- **falso positivo persistente** — uma detecção errada é rastreada como objeto real.

Isso afeta diretamente as métricas: a contagem pode ser inflada por fragmentação ou falsos positivos. Por isso a validação em produção é obrigatória, e a agregação por janela reduz o impacto de erros pontuais.

## 8.11 Contagem sem duplicata

Manter IDs estáveis não garante contagem correta. É preciso controlar o **estado do evento**:

- registrar que o track `k` já cruzou a linha naquele sentido;
- enquanto o track permanecer do outro lado, não gerar novo evento;
- se o track voltar a cruzar no sentido oposto, gerar novo evento.

O LAP resolve "quem é quem"; o controle de estado resolve "este evento já foi contado?".

---

# 9. Configuração e persistência

## 9.1 Separação entre regra e código

Sistemas de visão computacional têm dois tipos de informação:

- **lógica** — o que o programa faz (capturar, detectar, associar, testar);
- **parâmetros** — onde ficam as áreas, quais são os limiares, quais são as fontes de vídeo.

Misturar os dois torna o sistema frágil: qualquer mudança de câmera exige alteração de código, recompilação e novo deploy. A separação permite que a configuração seja alterada e versionada de forma independente.

## 9.2 YAML e PyYAML

**YAML** (*YAML Ain't Markup Language*) é um formato de serialização legível por humanos, com suporte a mapas, listas, aninhamento, comentários e tipos escalares.

**PyYAML** é a biblioteca Python que lê e escreve YAML. Em um sistema de monitoramento, o arquivo de configuração contém a definição das regiões de interesse por câmera.

Um exemplo baseado no formato do sistema:

```yaml
camera_0:
  capacidade: 50
  zonas:
    - id: hall
      tipo: roi
      pontos:
        - [29, 182]
        - [509, 6]
        - [611, 429]
        - [29, 429]
```

Cada câmera é uma chave; sob ela ficam a capacidade e a lista de zonas. Cada zona tem um identificador, um tipo (`roi` ou `tripwire`) e a geometria (lista de pontos). Zonas do tipo `tripwire` exigem um campo `direcao` (`entrada` ou `saida`), e uma zona pode declarar `roi_pontos` para combinar a linha com uma área de referência.

As vantagens são concretas:

- mudar a geometria sem alterar o código;
- versionar a configuração no Git, com histórico e revisão;
- adaptar o mesmo binário a ambientes diferentes;
- manter a configuração legível por pessoas não desenvolvedoras.

### Por que não variáveis de ambiente

Variáveis de ambiente são adequadas para segredos e parâmetros escalares simples. Não são adequadas para estruturas aninhadas como listas de vértices, múltiplas zonas e múltiplas câmeras. YAML mantém a estrutura explícita e validável.

### Por que não JSON

JSON é igualmente estruturado, mas não admite comentários e é mais verboso. Para configuração editada por humanos, YAML é mais adequado. Para troca de dados entre sistemas, JSON costuma ser preferível.

### Validação

A configuração precisa ser validada antes de ser usada. Um carregador robusto verifica:

- se o tipo da zona é conhecido;
- se a quantidade de pontos é suficiente (três para ROI, dois para tripwire);
- se os pontos são pares numéricos finitos;
- se a capacidade é positiva;
- se a direção do tripwire é válida.

Zonas inválidas devem ser ignoradas com aviso, não derrubar o processo.

## 9.3 PostgreSQL

**PostgreSQL** é um sistema de gerenciamento de banco de dados relacional, com conformidade com SQL, transações ACID, integridade referencial, suporte a tipos complexos e bom desempenho em concorrência.

O **psycopg2** é o driver Python que conecta a aplicação ao banco. Ele expõe conexões, cursores e comandos SQL parametrizados, que protegem contra injeção quando usados corretamente.

## 9.4 O que registrar

Conceitualmente, um evento relevante tem:

- **quando** — o instante da ocorrência;
- **onde** — a zona ou câmera;
- **o quê** — o tipo de ocorrência (entrada, saída, cruzamento);
- **qual identidade** — o track associado, quando aplicável.

Para métricas de ocupação e fluxo, o registro pode ser **agregado**:

- ocupação média por zona e janela de tempo;
- percentual de área ocupada;
- contagem de entradas e saídas por período;
- distribuição de permanência.

A escolha entre evento individual e métrica agregada não é apenas técnica: é uma decisão de privacidade. Eventos com identidade permitem reconstruir trajetórias; métricas agregadas não.

## 9.5 Fila e escrita em lote

A persistência não deve ocorrer no mesmo laço que processa o vídeo. O padrão é o de **produtor-consumidor**:

- **fila** — acumula os resultados produzidos;
- **escritor em lote** — consome a fila em uma thread separada e grava em blocos.

Isso resolve dois problemas:

1. **latência** — a escrita em disco/rede não bloqueia o processamento de frames;
2. **throughput** — inserções em lote são mais eficientes que inserções unitárias.

A fila absorve picos e desacopla os dois ritmos. Em contrapartida, precisa ser monitorada: se o banco ficar indisponível, a fila cresce e é necessário definir limite e política de descarte.

## 9.6 Privacidade e minimização de dados

Um sistema de monitoramento deve seguir o princípio de **minimização de dados**: coletar e persistir apenas o necessário para a finalidade declarada.

No contexto descrito, as decisões de privacidade são:

- **detecção de corpo**, sem face, sem reconhecimento facial, sem Re-ID e sem embedding;
- **frames voláteis**, sem gravação de vídeo ou imagem de pessoas;
- **IDs efêmeros**, mantidos apenas em memória;
- **saída agregada**, sem identificação individual e sem trajetória;
- nenhuma inferência de atributos sensíveis.

Isso tem consequência arquitetural direta: a identidade é usada para evitar contagem dupla durante o processamento, mas é descartada antes da persistência. O rastreamento existe para manter continuidade, não para reconhecer quem é quem.

O Anexo A registra como essas decisões aparecem na implementação atual.

## 9.7 Auditoria

A combinação de configuração versionada, banco relacional e métricas agregadas produz um sistema auditável:

- é possível reconstruir qual configuração estava ativa em cada período;
- é possível consultar o histórico de ocupação por zona;
- não é possível reconstruir a trajetória de uma pessoa específica, o que é intencional.

A auditoria recai sobre o **resultado agregado**, não sobre o indivíduo.

---

# 10. O fluxo completo: da câmera ao evento

## 10.1 As sete etapas

1. **OpenCV** captura frames da câmera e oferece ferramentas para manipular e desenhar sobre as imagens.
2. **YOLO** identifica os objetos em cada frame e informa classe e posição.
3. **NumPy** calcula informações numéricas: centroides, distâncias, matriz de custos.
4. **LAP** resolve a associação entre detecções e tracks; a lógica do tracker administra os IDs.
5. **OpenCV** aplica a regra espacial: verifica se o objeto está na ROI ou cruzou o Tripwire.
6. **PyYAML** fornece as configurações que definem regiões, linhas e parâmetros.
7. **PostgreSQL** armazena o resultado para consulta, auditoria e dashboards.

## 10.2 Fluxo de dados

```
câmera
  │
  ▼
OpenCV ──► frame (H, W, 3)
  │
  ▼
YOLO ──► [(classe, xyxy, confiança), ...]
  │
  ▼
NumPy ──► centroides + matriz de custos
  │
  ▼
LAP ──► [(track_id, detecção), ...]
  │
  ▼
OpenCV ──► presença/ocupação/cruzamento
  │
  ▼
agregação por zona/janela
  │
  ▼
fila ──► escritor em lote ──► PostgreSQL
```

O PyYAML não está no caminho de dados principal: ele define os parâmetros que as etapas de geometria e de regra espacial usam.

## 10.3 O que cada etapa garante — e o que não garante

| Etapa | Garante | Não garante |
|---|---|---|
| Captura | Frame válido em formato matricial | Qualidade suficiente da imagem |
| Detecção | Caixas com classe e confiança | Que toda pessoa tenha sido encontrada |
| Cálculo numérico | Posições e custos consistentes | Que a métrica de custo seja a ideal |
| Associação | Emparelhamento ótimo segundo o custo | Correção no mundo real |
| Regra espacial | Geometria aplicada corretamente | Que a geometria esteja bem configurada |
| Configuração | Parâmetros carregados e versionados | Que os valores sejam adequados |
| Persistência | Integridade e consultabilidade | Que o dado reflita a realidade sem erro |

Cada peça faz bem a sua parte; nenhuma delas, isoladamente, garante o resultado final. A qualidade do sistema é a composição das qualidades e dos erros de todas as etapas.

## 10.4 Modularidade

A modularidade traz três benefícios:

- **testabilidade** — cada etapa pode ser testada isoladamente, com entradas sintéticas;
- **substituibilidade** — trocar detector, banco ou formato de configuração não exige reescrever o restante;
- **observabilidade** — é possível instrumentar cada etapa para medir latência, taxa de erro e volume.

O custo é a complexidade de integração: mais interfaces, mais pontos de falha, mais configuração. O sistema assume esse custo porque o domínio exige evolução frequente.

---

# 11. Síntese conceitual

## 11.1 A frase que resume o pipeline

> A câmera fornece frames; o detector encontra objetos; o rastreador tenta manter suas identidades; as regras espaciais geram eventos; e a aplicação registra esses eventos.

## 11.2 As três distinções essenciais

### 1. Detecção ≠ rastreamento

A detecção identifica **o que aparece em um frame e onde está**. O rastreamento tenta descobrir **se uma detecção atual corresponde ao mesmo objeto observado em frames anteriores**, mantendo a identidade ao longo do tempo.

### 2. NumPy ≠ LAP

O **NumPy calcula**: centroides, distâncias, sobreposições, matrizes de custo. O **LAP decide**: qual emparelhamento minimiza o custo total. Um produz os números; o outro escolhe a associação.

### 3. ROI ≠ Tripwire

A **ROI é uma região**: responde "está dentro ou fora?". O **Tripwire é uma linha**: responde "cruzou de um lado para o outro?". São regras espaciais distintas, com eventos distintos.

## 11.3 O argumento de engenharia

O sistema não usa uma única biblioteca porque o problema tem partes de naturezas diferentes:

- sem OpenCV, não há entrada de vídeo nem geometria;
- sem YOLO, não há detecção;
- sem NumPy, os cálculos seriam lentos demais em Python puro;
- sem LAP, não há associação ótima entre frames;
- sem YAML, a configuração ficaria presa ao código;
- sem PostgreSQL, não há histórico consultável.

O critério de escolha de cada peça foi **adequação ao problema**, não novidade ou popularidade.

---

# 12. Perguntas técnicas de referência

## 12.1 Qual é a diferença entre detecção e rastreamento?

A detecção identifica o que aparece em um frame e onde está. O rastreamento tenta descobrir se uma detecção atual corresponde ao mesmo objeto observado em frames anteriores, mantendo sua identidade ao longo do tempo.

A detecção é espacial e instantânea; o rastreamento é temporal e depende de memória. Sem rastreamento, não é possível contar passagens sem duplicar.

## 12.2 Qual é a diferença entre NumPy e LAP?

O NumPy realiza operações numéricas: calcula centroides, distâncias, sobreposições e matrizes de custo. O LAP resolve o problema de associação: determina qual detecção atual deve ser relacionada a qual objeto acompanhado anteriormente.

Um calcula; o outro decide.

## 12.3 Qual é a diferença entre ROI e Tripwire?

A ROI é uma região, geralmente um polígono, e permite verificar se um objeto está dentro ou fora dela. O Tripwire é uma linha virtual e permite identificar quando um objeto cruza de um lado para o outro.

A primeira gera presença/ocupação; a segunda gera passagem.

## 12.4 O que significam IoU, Precision, Recall e mAP?

- **IoU** — mede a sobreposição entre a caixa prevista e a caixa de referência.
- **Precision** — entre as detecções realizadas, indica quantas estavam corretas.
- **Recall** — entre os objetos que deveriam ser encontrados, indica quantos o modelo detectou.
- **mAP** — métrica agregada que resume o desempenho de detecção, considerando precisão e recall em diferentes limiares.

## 12.5 Por que não usar sempre o modelo mais novo?

Porque a escolha depende do cenário. Precisão, velocidade, hardware, resolução, compatibilidade e latência precisam ser considerados em conjunto. O modelo mais recente não é automaticamente o mais adequado para toda aplicação.

## 12.6 O que acontece se duas pessoas se cruzam?

O rastreador pode trocar as identidades (ID switch) se as trajetórias forem próximas e as aparências semelhantes. Isso pode gerar contagem incorreta. As mitigações incluem parâmetros de associação, tolerância temporal, debounce e histerese, além de validação em produção.

## 12.7 Por que a contagem pode duplicar mesmo com rastreamento?

Porque a associação pode fragmentar um objeto em dois tracks (por oclusão ou falha de detecção) ou porque a regra de evento não mantém estado. A prevenção exige controle explícito: registrar que um track já cruzou a linha naquele sentido e não gerar novo evento enquanto ele permanecer do outro lado.

## 12.8 Por que a confiança de 98% não significa "98% de certeza"?

Porque é a pontuação de uma função aprendida, calibrada pelos dados de treino. Ela é comparável entre detecções do mesmo modelo, mas não é uma probabilidade universal de "ser humano". O limiar de confiança é escolhido em função do custo do erro.

## 12.9 Quais são os limites do sistema?

- A detecção depende de iluminação, resolução, ângulo e densidade da cena.
- Oclusões reduzem acerto e podem fragmentar o rastreamento.
- Objetos pequenos ou distantes podem ficar abaixo do limiar.
- A precisão medida em um dataset público não se transfere automaticamente para o ambiente real.
- A configuração é sensível a mudanças de posição de câmera e de resolução.

## 12.10 Como o sistema trata privacidade?

O sistema é desenhado para não identificar pessoas: detecta corpo, não face; mantém IDs apenas em memória; não grava frames; e persiste resultados agregados. Qualquer extensão que adicione reconhecimento facial, Re-ID ou persistência de trajetória muda a natureza do tratamento de dados e exige nova avaliação jurídica.

---

# 13. Glossário

| Termo | Definição |
|---|---|
| **Bounding box** | Retângulo que delimita um objeto detectado, expresso por coordenadas. |
| **ByteTrack** | Rastreador multiobjeto que associa detecções em duas etapas, incluindo detecções de baixa confiança. |
| **Centroide** | Centro geométrico de uma caixa ou objeto, usado para calcular deslocamento. |
| **Classificação** | Tarefa de atribuir uma classe a uma imagem inteira. |
| **CNN** | Rede Neural Convolucional; rede que usa convoluções para extrair características. |
| **COCO** | Dataset público com 80 categorias de objetos, usado para treinar e avaliar detectores. |
| **Confiança (score)** | Pontuação atribuída pelo modelo a uma detecção; não é probabilidade calibrada universal. |
| **Convolução** | Operação que desliza um kernel sobre a imagem, calculando produtos internos. |
| **CrowdHuman** | Dataset voltado à detecção de pessoas em multidões. |
| **Dataset** | Conjunto de dados (imagens e rótulos) usado para treinar ou avaliar. |
| **Debounce** | Exigência de persistência mínima de um track antes de gerar evento. |
| **Detecção** | Tarefa de localizar objetos e classificá-los, devolvendo caixas. |
| **Dwell time** | Tempo de permanência de um objeto em uma zona. |
| **Época (epoch)** | Uma passagem completa pelo conjunto de treino. |
| **FPS** | Frames por segundo; taxa de processamento de vídeo. |
| **Headless** | Variante de biblioteca sem dependências de interface gráfica. |
| **Histerese** | Margem de distância que evita oscilações de um objeto próximo a um limiar. |
| **Húngaro (algoritmo)** | Método de Kuhn (1955) para resolver o problema de atribuição linear. |
| **ID efêmero** | Identificador temporário de um objeto rastreado, mantido apenas em memória. |
| **IoU** | *Intersection over Union*; medida de sobreposição entre duas caixas. |
| **Kernel / filtro** | Pequena matriz de pesos que desliza pela imagem para detectar padrões. |
| **LAP** | *Linear Assignment Problem*; problema de encontrar o emparelhamento de custo mínimo. |
| **mAP** | *mean Average Precision*; métrica que resume a qualidade de detecções. |
| **Matriz de custos** | Tabela com o custo de associar cada detecção a cada track. |
| **NMS** | *Non-Maximum Suppression*; filtro que remove caixas sobrepostas. |
| **Normalização** | Conversão de valores para uma escala adequada ao modelo. |
| **NumPy** | Biblioteca de arrays do Python com operações vetorizadas. |
| **Oclusão** | Situação em que um objeto esconde total ou parcialmente outro. |
| **ONNX** | Formato aberto de intercâmbio de modelos entre frameworks. |
| **OpenCV** | Biblioteca de captura, processamento de imagem, geometria e desenho. |
| **Overfitting** | Memorização do treino com perda de generalização. |
| **Pixel** | Menor unidade de uma imagem digital. |
| **psycopg2** | Driver Python para PostgreSQL. |
| **PyYAML** | Biblioteca Python para ler e escrever YAML. |
| **Quantização** | Conversão de um sinal contínuo em valores discretos. |
| **ROI** | *Region of Interest*; região delimitada da imagem. Responde "está dentro?". |
| **Segmentação** | Tarefa de classificar pixels ou delimitar máscaras de objetos. |
| **Shortcut learning** | Aprendizado de correlações espúrias em vez da característica relevante. |
| **TensorRT** | Otimizador de inferência da NVIDIA para GPUs. |
| **Tracking** | Rastreamento; manutenção de identidade ao longo do tempo. |
| **Tripwire** | Linha virtual que detecta cruzamento. Responde "cruzou?". |
| **Vetorização** | Aplicação de operações a blocos de dados, sem laços item a item. |
| **Vision Transformer (ViT)** | Arquitetura que aplica atenção a patches de imagem. |
| **YOLO** | Família de detectores de estágio único, voltada a eficiência e baixa latência. |

---

# 14. Referências

- KRIZHEVSKY, A.; SUTSKEVER, I.; HINTON, G. **ImageNet Classification with Deep Convolutional Neural Networks**. *NeurIPS*, 2012.
- KUHN, H. W. **The Hungarian method for the assignment problem**. *Naval Research Logistics Quarterly*, v. 2, n. 1–2, p. 83–97, 1955.
- REN, S.; HE, K.; GIRSHICK, R.; SUN, J. **Faster R-CNN: Towards Real-Time Object Detection with Region Proposal Networks**. *NeurIPS*, 2015.
- REDMON, J.; DIVVALA, S.; GIRSHICK, R.; FARHADI, A. **You Only Look Once: Unified, Real-Time Object Detection**. *CVPR*, 2016.
- LIN, T.-Y. et al. **Microsoft COCO: Common Objects in Context**. *ECCV*, 2014.
- BEWLEY, A. et al. **Simple Online and Realtime Tracking**. *ICIP*, 2016.
- ZHANG, Y. et al. **ByteTrack: Multi-Object Tracking by Associating Every Detection Box**. *ECCV*, 2022.
- WANG, A. et al. **YOLOv10: Real-Time End-to-End Object Detection**. *arXiv:2405.14458*, 2024.
- DOSOVITSKIY, A. et al. **An Image is Worth 16x16 Words: Transformers for Image Recognition at Scale**. *ICLR*, 2021.
- ULTRALYTICS. **YOLOv8 / YOLO26 documentation**. Documentação técnica, 2023–2025.
- OPENCV. **OpenCV documentation**. Documentação técnica.

---

# Anexo A — Nota sobre o estado atual da implementação

Este anexo registra como os conceitos do documento aparecem no sistema em operação. O conteúdo conceitual permanece válido; as observações abaixo são de escopo e de precisão.

## A.1 Detector em uso

O runtime prefere `resultados/best.pt`, um detector de corpo treinado com o dataset CrowdHuman, e usa `models/yolo26n.pt` como fallback. O ecossistema é o Ultralytics; o que muda em relação aos exemplos genéricos é o peso carregado e o domínio de treino.

## A.2 Tripwire

A implementação do Tripwire existe, mas está **desativada** no código atual (`zona.py`, `overlay.py` e `main.py` comentados). O escopo vigente é contagem/ocupação por ROI. O conceito permanece parte da arquitetura prevista.

## A.3 Ocupação por interseção de área

A ocupação não é medida apenas por teste de ponto. A implementação calcula a interseção de máscaras — `Área(Pessoas) ∩ Área(ROI)` — usando o terço inferior de cada bounding box como região de apoio, e produz um percentual de área ocupada (`pct_area`).

## A.4 Persistência

O banco não armazena `track_id` nem coordenadas individuais. São gravadas métricas agregadas por zona e janela (`metricas_fluxo_zona`), além de heatmap e permanência agregada. A escrita ocorre por fila e em lote, em thread separada do loop de vídeo.

## A.5 Dependência de OpenCV

A recomendação de `opencv-python-headless` é adequada para deploy sem GUI, mas o `requirements.txt` atual declara `opencv-python`.

## A.6 Versões declaradas

| Biblioteca | Versão |
|---|---|
| ultralytics | 8.4.121 |
| opencv-python | 5.0.0.93 |
| numpy | 2.5.2 |
| lap | 0.5.13 |
| pyyaml | 6.0.3 |
| psycopg2-binary | >= 2.9.9 |

---

# Anexo B — Números e fórmulas

## B.1 Contagem de dados de imagem

| Grandeza | Cálculo | Resultado |
|---|---|---|
| Pixels em Full HD | 1920 × 1080 | 2.073.600 |
| Valores por frame RGB | 2.073.600 × 3 | 6.220.800 |
| Valores por segundo a 30 fps | 6.220.800 × 30 | 186.624.000 |
| Níveis por canal de 8 bits | 2⁸ | 256 |
| Bits por pixel RGB | 8 × 3 | 24 |

## B.2 Fórmulas

**IoU:**

```
IoU(A, B) = área(A ∩ B) / área(A ∪ B)
```

**Precisão e recall:**

```
Precisão = VP / (VP + FP)
Recall   = VP / (VP + FN)
```

**Centroide:**

```
cx = (x1 + x2) / 2
cy = (y1 + y2) / 2
```

**Distância euclidiana:**

```
d = √((x2 − x1)² + (y2 − y1)²)
```

**Área de polígono (shoelace):**

```
Área = |Σ (x_i · y_{i+1} − x_{i+1} · y_i)| / 2
```

**Lado de um ponto em relação a uma linha:**

```
lado(P) = (x2 − x1) · (Py − y1) − (y2 − y1) · (Px − x1)
```

**Convolução discreta:**

```
saída[i, j] = Σ_u Σ_v entrada[i + u, j + v] · kernel[u, v]
```

**Normalização min-max:**

```
x_norm = (x − min) / (max − min)
```

**Padronização:**

```
x_norm = (x − média) / desvio
```

## B.3 Conversões úteis

| De | Para | Fator |
|---|---|---|
| Resolução 1280 × 720 | 1920 × 1080 | ×2,25 em área |
| 30 fps | intervalo entre frames | 33,3 ms |
| 15 fps | intervalo entre frames | 66,7 ms |
| 8 bits | valores possíveis | 0–255 |

---

*Documento técnico de referência sobre visão computacional aplicada a monitoramento por ROI e Tripwire. Conteúdo organizado a partir dos temas apresentados; verificação de aderência à implementação no Anexo A.*
