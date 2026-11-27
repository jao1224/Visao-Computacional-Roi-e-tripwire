Verifiquei o cálculo de área executando o código, não só lendo. Resumo primeiro: a matemática está correta, mas a entrada está errada — o ROI está em coordenadas de 640×480 e o vídeo é 1280×720.
Onde está
Arquivo	Linhas	Papel
zona.py	198–230	calcular_intersecao_area_roi — o cálculo em si
zona.py	232–300	atualizar_ocupacao — contagem por pessoa + chama o cálculo de área
overlay.py	82–92	recalcula as mesmas máscaras só para pintar o vermelho
Como é feito
São duas métricas independentes:
1. ocupacao (contagem) — por track, testa se algum ponto está dentro do polígono: pé (centro-inferior), depois centro da caixa, e se nada bater, os cantos superiores quando a caixa cruza o ROI. Cada track conta no máximo 1, resultado limitado a capacidade.
2. pct_area (área) — rasterização de máscaras:
roi_mask      = fillPoly(polígono, 1)                 → area_roi_px = soma dos pixels
pessoas_mask  = união dos retângulos [y2-0,35·h , y2] → faixa inferior de cada caixa
interseção    = roi_mask AND pessoas_mask             → area_ocupada_px
pct_area      = 100 · area_ocupada_px / area_roi_px
A faixa de 35% inferior é uma aproximação da área de contato com o chão (pés), não do corpo inteiro.
Resultado dos testes que rodei
Cenário	ocupacao	pct_area
Pé dentro do ROI	1	9,57%
Corpo cobrindo o ROI inteiro	1	35,64%
Centro dentro, pé fora	1	0,0%
Pessoa fora do ROI	0	0,0%
2 pessoas exatamente sobrepostas	2	9,57% (não soma)
60 pessoas	50 (clamp)	9,57%
O que está certo
- Sobreposição não duplica: é união de máscara, então pct_area nunca passa de 100% mesmo com 50 pessoas na mesma célula.
- Clamp de capacidade e clamp das caixas ao frame funcionam (caixa saindo pela borda inferior vira 0, não valor negativo).
- ROI degenerado (área 0) retorna 0 em vez de dividir por zero.
- Contagem por track nunca conta a mesma pessoa duas vezes.
Achados (ordem de gravidade)
1. ROI em escala errada — grave. config/zonas.yaml tem coordenadas até (611, 429), ou seja, calibrado para 640×480 (o zonas_visualizacao.png é exatamente 640×480). O vídeo-amostra é 1280×720 e não existe resize em nenhum lugar do pipeline. Resultado: o polígono é aplicado em pixels absolutos sobre uma imagem 4× maior — cobre ~22% do frame, no canto superior esquerdo. Toda leitura de área e contagem nesse vídeo está medindo a região errada.
2. pct_area não mede o que o nome sugere. O docstring diz "percentual da área do ROI coberta por pessoas", mas como só a faixa de 35% entra, uma pessoa cobrindo o ROI inteiro dá 35,64%, não 100%. O teto prático do indicador é ~35%.
3. Contagem e área podem discordar. "Centro dentro, pé fora" → ocupacao = 1 e pct_area = 0. São réguas diferentes e nada reconcilia as duas — no card do overlay aparece OCUP 1 | AREA 0.0%.
4. Custo relevante para o limite de 5 ms. Medido: 0,90 ms por zona/frame em 640×480 e 2,50 ms em 1280×720. E é feito duas vezes por frame (zona.py calcula e descarta a máscara; overlay.py recalcula). Com 1 zona a 720p já são ~5 ms só nisso, antes do YOLO.
5. Constante 0.35 duplicada em zona.py:222 e overlay.py:89. Se uma mudar, o desenho passa a mentir sobre a métrica.
6. Rasterização inclusiva: quadrado 100×100 vira 10.201 px (+2%). Não distorce o percentual (numerador e denominador usam o mesmo tipo de máscara), mas explica por que area_roi_px nunca é o valor geométrico exato.
Quer que eu corrija algum? Minha recomendação de ordem: (1) normalizar as coordenadas do ROI pela resolução real (ou fixar a resolução de trabalho com resize explícito), (4) passar a máscara já calculada para o overlay em vez de recalcular, e (2)/(5) corrigir docstring + extrair a constante. O (3) é decisão de produto: ou você aceita as duas réguas, ou a área passa a usar a caixa inteira.
Não alterei nenhum arquivo nem commitei — foi só verificação.