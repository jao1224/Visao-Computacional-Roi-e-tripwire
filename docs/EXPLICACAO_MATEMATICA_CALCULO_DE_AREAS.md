# Cálculo de Área e Ocupação por ROI — Formulação Matemática

**Projeto:** Visão Computacional para Hotelaria (analytics de fluxo, escopo ROI-only)
**Implementação:** `zona.py` — `calcular_intersecao_area_roi()` (linhas 198–230) e
`atualizar_ocupacao()` (linhas 232–300)
**Data:** 28/10/2026

---

## 1. Notação

Seja o domínio da imagem

$$\Omega = [0,W)\times[0,H)\subset\mathbb{R}^2,$$

com $W$ e $H$ em pixels. No pipeline, $(W,H) = (1280,720)$ para o vídeo-amostra.

A **Região de Interesse** (ROI) é um polígono simples

$$P = \operatorname{pol}(v_1,\dots,v_m),\qquad v_k=(x_k,y_k)\in\Omega,$$

fornecida no `config/zonas.yaml`. Para a zona `hall`, $m=4$ e
$v_1=(29,182)$, $v_2=(509,6)$, $v_3=(611,429)$, $v_4=(29,429)$.

Cada detecção $i$ (uma pessoa no frame) produz uma caixa delimitadora
(*bounding box*)

$$B_i = [a_i,b_i]\times[c_i,d_i],\qquad a_i<b_i,\; c_i<d_i,$$

com altura $h_i = d_i-c_i$.

---

## 2. Área do ROI — fórmula do laço (shoelace)

A área de um polígono simples com vértices na ordem dos lados é

$$A(P)=\frac{1}{2}\left|\sum_{k=1}^{m}\bigl(x_k y_{k+1}-x_{k+1}y_k\bigr)\right|,\qquad v_{m+1}\equiv v_1. \tag{1}$$

Para a ROI `hall`:

$$A(P) = 182\,373\ \text{px}^2.$$

Como o frame de calibração é $640\times480 = 307\,200\ \text{px}^2$,
a ROI ocupa

$$\frac{A(P)}{640\cdot 480}=59{,}37\%$$

do frame. Isso é consistente com o `zonas_visualizacao.png`, que mede exatamente
$640\times480$.

---

## 3. Região ocupada — faixa de contato

A área que uma pessoa ocupa **no chão** é aproximada pela faixa inferior de sua
caixa, parametrizada por $\alpha\in(0,1)$ (no código, $\alpha = 0{,}35$):

$$S_i(\alpha) = [a_i,b_i]\times\bigl[d_i-\alpha h_i,\; d_i\bigr]. \tag{2}$$

A altura da faixa é $\alpha h_i$ e sua área é

$$A(S_i)=\alpha\,h_i\,(b_i-a_i). \tag{3}$$

A região ocupada por $n$ pessoas é a **união**

$$S=\bigcup_{i=1}^{n} S_i(\alpha). \tag{4}$$

> **Ponto central:** o código **não soma** áreas individuais. Ele constrói a
> máscara binária da união, isto é, a função indicadora
> $\mathbf{1}_S = \max_i \mathbf{1}_{S_i} = 1-\prod_i(1-\mathbf{1}_{S_i})$,
> saturando em 1 nas sobreposições. É isso que impede que duas pessoas
> sobrepostas contem duas vezes.

---

## 4. Índice de cobertura de área

O indicador exibido como `AREA x%` é a razão entre a área da interseção e a área
do ROI:

$$\boxed{\;\kappa=\frac{A(P\cap S)}{A(P)}\in[0,1],\qquad \text{pct\_area}=100\,\kappa\;} \tag{5}$$

A figura geométrica é: recorta-se da ROI apenas a parte coberta pelas faixas de
contato e divide-se pela área total da ROI.

### 4.1 Propriedades

**(P1) Limitação.** Como $P\cap S\subseteq P$, segue $0\le\kappa\le 1$. O
indicador nunca passa de 100%, qualquer que seja $n$.

**(P2) Monotonicidade.** Se $S\subseteq S'$, então $A(P\cap S)\le A(P\cap S')$ e
portanto $\kappa(S)\le\kappa(S')$.

**(P3) Subaditividade (ausência de dupla contagem).** Pela inclusão-exclusão
para medidas,

$$A\bigl(P\cap(S_1\cup S_2)\bigr)=A(P\cap S_1)+A(P\cap S_2)-A(P\cap S_1\cap S_2). \tag{6}$$

Logo

$$\kappa(S_1\cup S_2)=\kappa(S_1)+\kappa(S_2)-\kappa(S_1\cap S_2)\;\le\;\kappa(S_1)+\kappa(S_2).$$

Se as duas pessoas ocupam exatamente a mesma área, $\kappa(S_1\cap S_2)=\kappa(S_1)$
e a união não acrescenta nada — que é o comportamento correto para densidade
superficial.

**(P4) Invariância por translação.** $\kappa$ não muda se ROI e caixas são
transladadas juntas; **mas não é invariante por escala** — ver §6.

**(P5) Adimensionalidade.** $\kappa$ é razão de áreas, portanto independe da
unidade (pixel, cm²), desde que numerador e denominador usem a mesma unidade.

### 4.2 Exemplo numérico elementar

ROI quadrada de $100\times100$ px e uma pessoa cuja caixa é exatamente
$100\times100$ px sobre a ROI:

- faixa: $100\times(0{,}35\cdot100)=100\times35$;
- $A(P)=10\,000$, $A(P\cap S)=3\,500$;
- $\kappa = 0{,}35$, ou seja, **35%**, e **não 100%**.

Esse é o resultado mais contraintuitivo do modelo: a métrica mede a fração do
ROI coberta pela **faixa de contato com o chão**, não pela silhueta inteira. O
teto prático do indicador é $\alpha$ quando a altura da caixa é próxima da
altura do ROI.

---

## 5. Discretização (o que a implementação realmente calcula)

Em imagem digital não se calcula a medida contínua $A(\cdot)$, e sim a
cardinalidade de conjuntos de pixels:

$$P_d=\{(i,j)\in\mathbb{Z}^2 : (i,j)\in P\},\qquad
\kappa_d=\frac{|P_d\cap S_d|}{|P_d|}. \tag{7}$$

O `cv2.fillPoly` rasteriza o polígono com **borda inclusiva**: os pixels sobre
o contorno também recebem 1. Para um retângulo alinhado aos eixos de dimensões
$w\times h$, isso produz

$$|P_d|=(w+1)(h+1),$$

logo o viés relativo é

$$\frac{|P_d|}{A(P)}-1=\frac{1}{w}+\frac{1}{h}+\frac{1}{wh}. \tag{8}$$

| Caso | Contínuo | Discreto | Viés |
|---|---|---|---|
| Quadrado $100\times100$ | 10 000 | 10 201 | +2,01% |
| ROI `hall` (polígono real) | 182 373 | 183 232 | +0,47% |

O viés é da ordem de $\text{perímetro}/\text{área}$ e **cancela parcialmente** em
$\kappa_d$, porque numerador e denominador usam a mesma regra de rasterização.
Ele explica por que `area_roi_px` nunca é o valor geométrico exato.

Exemplo do §4.2 no domínio discreto:

$$\kappa_d=\frac{3\,636}{10\,201}=0{,}3564\;\Rightarrow\;35{,}64\%,$$

contra $35{,}00\%$ no contínuo.

---

## 6. Sistema de coordenadas — o erro encontrado na verificação

As coordenadas do YAML estão no **espaço de calibração** $(W_c,H_c)=(640,480)$.
O pipeline processa o frame em $(W_f,H_f)=(1280,720)$, **sem reescalar**. A
transformação correta seria a aplicação afim

$$T:(x,y)\mapsto (s_x x,\; s_y y),\qquad s_x=\frac{W_f}{W_c}=2,\quad s_y=\frac{H_f}{H_c}=1{,}5. \tag{9}$$

Consequências:

**(a) A área escala pelo determinante:**

$$A\bigl(T(P)\bigr)=s_x s_y\,A(P)=3\cdot182\,373=547\,119\ \text{px}^2.$$

**(b) Não existe escala uniforme válida.** Como

$$\frac{W_c}{H_c}=\frac{4}{3}\neq\frac{16}{9}=\frac{W_f}{H_f},$$

tem-se $s_x\neq s_y$. Uma única constante $s$ preservaria a **forma** do
polígono apenas com *letterbox* (faixas de padding) ou corte (*crop*) — caso
contrário, distorce a região. Formalmente, $T$ preserva forma se e somente se
$s_x=s_y$.

**(c) O que o código faz hoje** é $s_x=s_y=1$: interpreta as coordenadas de
calibração como pixels do frame grande. Então a ROI cobre

$$\frac{182\,373}{1280\cdot720}=19{,}79\%$$

do frame, em vez dos $59{,}37\%$ do frame de calibração, e deslocada para o
canto superior esquerdo. Pessoas detectadas na escala real (2× maior em $x$)
caem majoritariamente **fora** do polígono, e tanto a contagem quanto $\kappa$
ficam subestimadas.

---

## 7. A segunda métrica: contagem de pessoas

O `OCUP n` não vem da área; é uma contagem cardinal. Para cada detecção $i$,

$$\chi_i=\mathbf{1}\bigl[p_i\in P\bigr]\ \lor\ \mathbf{1}\bigl[c_i\in P\bigr]\ \lor\ \mathbf{1}\bigl[\text{cantos}\in P\bigr], \tag{10}$$

com $p_i=\bigl(\tfrac{a_i+b_i}{2},\,d_i\bigr)$ (centro-inferior, o "pé") e
$c_i=\bigl(\tfrac{a_i+b_i}{2},\,\tfrac{c_i+d_i}{2}\bigr)$ (centro da caixa).
Então

$$N=\min\Bigl(C,\ \sum_{i=1}^{n}\chi_i\Bigr), \tag{11}$$

onde $C$ é a capacidade da zona (no YAML, $C=50$).

O teste de pertinência $p\in P$ é feito pelo método do **número de cruzamentos**
(ray casting): traça-se um raio de $p$ ao infinito e conta-se quantas arestas do
polígono ele cruza; o ponto é interno se e somente se o número for ímpar.

### 7.1 As duas métricas não são conversíveis

$N\in\mathbb{N}$ é uma contagem de pessoas; $\kappa\in[0,1]$ é uma fração de
área. **Não existe** função $f$ tal que $N=f(\kappa)$ em geral:

- 2 pessoas lado a lado, cada uma cobrindo metade do ROI, e 1 pessoa cobrindo o
  ROI inteiro podem produzir o mesmo $\kappa$ e $N$ diferentes;
- uma pessoa com o centro dentro e os pés fora do ROI produz
  $N=1$ e $\kappa=0$ (verificado: `OCUP 1 | AREA 0.0%`).

São réguas distintas: uma conta corpos, a outra mede superfície de piso ocupada.

---

## 8. Complexidade

Por zona e por frame, com $n$ caixas:

| Etapa | Custo |
|---|---|
| Alocação das máscaras ($H\times W$, `uint8`) | $\Theta(WH)$ |
| `fillPoly` da ROI | $O(m + |P_d|)$ |
| Retângulos das faixas | $O\!\left(\sum_i w_i h_i\right)$ |
| Interseção + soma | $\Theta(WH)$ |

Total: $\Theta\!\left(WH+\sum_i w_i h_i\right)$ em tempo e $\Theta(WH)$ em memória.

Medido na implementação atual (5 caixas, 1 zona):

| Resolução | Tempo por zona/frame |
|---|---|
| $640\times480$ | 0,90 ms |
| $1280\times720$ | 2,50 ms |

O cálculo é executado **duas vezes por frame**: em `zona.py` (métrica) e
novamente em `overlay.py` (pintura da interseção). Isso dobra o custo acima.

---

## 9. Resultados da verificação numérica

ROI quadrada $100\times100$ px, frame $640\times480$, executando a função real:

| Cenário | $N$ | $\kappa$ |
|---|---|---|
| Pé dentro do ROI | 1 | 9,57% |
| Corpo cobrindo a ROI inteira | 1 | 35,64% |
| Centro dentro, pé fora | 1 | 0,00% |
| Pessoa fora do ROI | 0 | 0,00% |
| 2 pessoas exatamente sobrepostas | 2 | 9,57% (não soma) |
| 60 pessoas | 50 ($C$) | 9,57% |

A linha "2 pessoas sobrepostas" confirma numericamente (P3): somar daria
$19{,}14\%$, a união dá $9{,}57\%$.

---

## 10. Hipóteses e limites do modelo

1. **A caixa superestima a silhueta.** $A(B_i)\ge A(\text{silhueta}_i)$, logo
   $\kappa$ é um **limite superior** da cobertura real do piso.
2. **$\alpha=0{,}35$ é empírico.** Como $S_i(\alpha)$ é monótona em $\alpha$,
   $\kappa(\alpha)$ também é; valores diferentes de $\alpha$ mudam a escala do
   indicador sem mudar sua definição.
3. **Oclusão total não é medida.** Pessoa sem detecção não tem caixa, logo
   $\kappa$ subestima nesse caso.
4. **Área em pixels ≠ área física.** Para "$pessoas/m^2$" seria necessário
   calibrar o plano do chão por homografia, obtendo uma matriz $3\times3$ que
   mapeia pixels para metros.
5. **Dependência de resolução** (§6): o indicador só é comparável entre câmeras
   se todas usarem o mesmo espaço de coordenadas.

---

## 11. Como reproduzir

```bash
# área do ROI pela fórmula do laço e valores discretos
PYTHONPATH=. .venv/bin/python - <<'EOF'
ROI = [(29,182),(509,6),(611,429),(29,429)]
s = sum(ROI[k][0]*ROI[(k+1)%4][1] - ROI[(k+1)%4][0]*ROI[k][1] for k in range(4))
print(abs(s)/2)          # 182373.0
EOF

# execução da função real com geometria controlada
PYTHONPATH=. .venv/bin/python -c "
import zona
print(zona.calcular_intersecao_area_roi([(0,(100,100,200,200),0.9)],
      [[100,100],[200,100],[200,200],[100,200]], (480,640))[:3])"

# suíte de testes existente
.venv/bin/python -m pytest tests/test_zona.py -q
```

---

## 12. Síntese

O modelo é uma **razão de medidas** sobre um recorte geométrico:

$$\text{pct\_area}=100\cdot\frac{A\bigl(P\cap\bigcup_i S_i(\alpha)\bigr)}{A(P)},
\qquad S_i(\alpha)=[a_i,b_i]\times[d_i-\alpha h_i,d_i].$$

A implementação substitui $A(\cdot)$ por cardinalidade de pixels e a união por
saturação de máscara, preservando as propriedades (P1)–(P3). A formulação está
correta; o que está incorreto, na configuração atual, é o **espaço de
coordenadas** em que $P$ é interpretado (§6), e o nome do indicador sugere uma
cobertura de silhueta que o modelo não calcula (§4.2).
