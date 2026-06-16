# BB84 — Protocolo de Distribuição de Chaves Quânticas

## O que é isto

Implementação em Python puro do protocolo BB84, proposto por Charles Bennett e Gilles Brassard em 1984. É a base de praticamente todo o QKD moderno.

A ideia central é usar as propriedades da mecânica quântica — nomeadamente o teorema da não-clonagem e o colapso da função de onda — para distribuir uma chave criptográfica de forma segura entre dois pontos (Alice e Bob), de forma que qualquer tentativa de escuta (Eve) seja detectável.

> **Atenção**: isto é uma **simulação clássica** do protocolo. Não há qubits reais aqui — simulamos o comportamento estatístico do protocolo. Para uma implementação real precisavas de hardware quântico (fontes de fotão único, detectores SPD, polarizadores, etc.).

---

## Como funciona o protocolo

### As bases

BB84 usa dois pares de estados conjugados:

| Base | 0 | 1 |
|---|---|---|
| Rectilinear (R) | `\|0⟩` horizontal | `\|1⟩` vertical |
| Diagonal (D) | `\|+⟩` 45° | `\|-⟩` 135° |

O truque: se Bob medir numa base diferente da que Alice usou para preparar, o resultado é completamente aleatório. Não há forma de "adivinhar" a base sem perturbação.

### Passos do protocolo

```
1. Alice gera n bits aleatórios e n bases aleatórias
2. Alice codifica cada bit num fotão e envia pelo canal quântico
3. Bob mede cada fotão com bases escolhidas aleatoriamente
4. [Canal clássico público] Alice e Bob comparam apenas as bases (não os bits!)
5. Descartam as posições onde as bases não coincidiram (sifting)
6. Sacrificam uma fracção dos bits restantes para estimar o QBER
7. Se QBER > 11% → abortam (Eve está a escutar)
8. Error correction + Privacy amplification → chave final
```

### Porque é que Eve é detectável

Se Eve interceta e re-envia os fotões (intercept-resend attack):
- Eve não sabe as bases de Alice → acerta em ~50% das bases
- Quando erra a base, o fotão colapsa para um estado errado
- Bob ao medir recebe resultados errados em ~25% dos casos
- O QBER sobe de ~0% para ~25% → detecção inevitável

Para ataques mais sofisticados (intercept-resend em bases óptimas, ataques colectivos) o limiar de QBER muda, mas a detectabilidade mantém-se.

---

## Estrutura do código

```
bb84.py
├── gerar_bits_aleatorios(n)
├── gerar_bases_aleatorias(n)
├── codificar_qubit(bit, base)       ← representação do estado quântico
├── medir_qubit(estado, base)        ← simula o colapso da função de onda
├── reconciliar_bases(bases_a, bases_b)  ← sifting
├── estimar_qber(bits_a, bits_b, indices, fracao)
├── extrair_chave(bits, indices)
├── simular_eve(estados, bases_eve)  ← ataque intercept-resend
├── bits_para_hex(bits)
└── protocolo_bb84(n_fotoes, com_eve, verbose)
```

---

## Como correr

Não precisas de instalar nada — usa só a biblioteca standard:

```bash
python bb84.py
```

O script corre dois cenários sequencialmente: sem Eve e com Eve.

Para usar como módulo:

```python
from bb84 import protocolo_bb84

# Sem adversário
chave_alice, chave_bob, qber = protocolo_bb84(n_fotoes=2000, com_eve=False)

# Com Eve
chave_alice, chave_bob, qber = protocolo_bb84(n_fotoes=2000, com_eve=True)

if chave_alice is None:
    print("Protocolo abortado - Eve detectada")
```

---

## Notas sobre a implementação

**Sifting esperado ~50%**: cada um escolhe a base independentemente com probabilidade 1/2, logo a taxa de coincidência esperada é 1/2.

**QBER teórico com Eve**: num ataque intercept-resend perfeito, Eve introduz 25% de erros. O threshold de segurança para BB84 é geralmente citado como ~11% para ataques individuais (Mayers 2001, Shor & Preskill 2000). Para ataques colectivos a análise é mais complexa.

**Privacy amplification**: não está implementada neste ficheiro (está no `qkd_simulation.py`). Para uma chave verdadeiramente segura, após o error correction é necessário aplicar PA para comprimir a chave e eliminar qualquer informação que Eve possa ter recolhido.

**O que está a mais**: `random.seed(42)` no `__main__` serve para reprodutibilidade ao testar. Em produção, jamais se usa seed fixo num protocolo criptográfico.

---

## Parâmetros relevantes

| Parâmetro | Valor típico | Notas |
|---|---|---|
| `n_fotoes` | 1000–10000 | Mais fotões → chave mais longa |
| `fracao_teste` | 0.2 (20%) | Trade-off: mais teste = melhor estimativa QBER mas menos chave |
| Threshold QBER | 11% | Para ataques individuais; valores na literatura variam |

---

## Referências

- Bennett, C. H., & Brassard, G. (1984). *Quantum cryptography: Public key distribution and coin tossing*. Proc. IEEE Int. Conf. Computers, Systems and Signal Processing.
- Shor, P. W., & Preskill, J. (2000). *Simple Proof of Security of the BB84 Quantum Key Distribution Protocol*. PRL 85.
- Nielsen, M. A., & Chuang, I. L. (2010). *Quantum Computation and Quantum Information*. Cap. 12.
- Gisin, N., Ribordy, G., Tittel, W., & Zbinden, H. (2002). *Quantum cryptography*. Rev. Mod. Phys. 74.
