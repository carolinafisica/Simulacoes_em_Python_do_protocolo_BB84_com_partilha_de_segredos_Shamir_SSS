# Shamir's Secret Sharing

## O que é isto

Implementação do esquema de partilha de segredos proposto por Adi Shamir em 1979. É um dos resultados mais elegantes em criptografia, e curiosamente a sua segurança é **incondicional** — não depende de assunções computacionais, ao contrário de RSA ou curvas elípticas.

O esquema resolve o seguinte problema: como distribuir um segredo por n pessoas, de forma que qualquer t delas consigam reconstrui-lo, mas t-1 não saibam absolutamente nada sobre o segredo?

---

## A matemática por trás

### Interpolação polinomial

O teorema fundamental: **um polinómio de grau t-1 fica completamente determinado por t pontos (distintos)**. Com t-1 pontos ou menos, há infinitos polinómios que os satisfazem.

Então, para um esquema (t, n):

1. Escolher um polinómio aleatório f(x) de grau t-1 com f(0) = segredo
2. Dar a cada participante i a sua share: o ponto (i, f(i))
3. Para reconstruir: qualquer t participantes usam interpolação de Lagrange para encontrar f(0)

### Porquê em GF(p) e não nos inteiros?

Esta foi a parte que me fez mais confusão ao princípio. Se trabalharmos com polinómios nos inteiros normais, t-1 shares revelam informação parcial sobre o segredo — podes estreitar o intervalo de valores possíveis por eliminação. O esquema não seria information-theoretically secure.

Sobre um **corpo finito GF(p)** (inteiros mod p, com p primo), isso não acontece: qualquer conjunto de t-1 pontos é consistente com qualquer valor de segredo com probabilidade uniforme.

### Fórmula de Lagrange

Dados t pontos (x₁, y₁), ..., (xₜ, yₜ), o valor f(0) é:

```
f(0) = Σᵢ yᵢ · Lᵢ(0)   (mod p)

onde  Lᵢ(0) = ∏_{j≠i} (-xⱼ) / (xᵢ - xⱼ)   (mod p)
```

As divisões são inversos multiplicativos em GF(p), calculados por:

```
a⁻¹ ≡ a^(p-2)  (mod p)   [Pequeno Teorema de Fermat]
```

---

## Estrutura do código

```
shamir_secret_sharing.py
│
├── verificar_primo(n, k)          ← Miller-Rabin
├── inverso_modular(a, p)          ← via Fermat
│
├── gerar_polinomio(segredo, t, p) ← coeficientes aleatórios
├── avaliar_polinomio(coefs, x, p) ← método de Horner
│
├── gerar_shares(segredo, t, n, p) ← gera n shares
├── reconstruir_segredo(shares, p) ← interpolação de Lagrange
├── interpolacao_lagrange(shares, p)
│
├── texto_para_inteiro(txt)
├── inteiro_para_texto(n)
│
└── demos:
    ├── demo_basica()
    ├── demo_texto()
    ├── demo_seguranca_informacao()
    └── demo_aplicacao_qkd()
```

---

## Como correr

Sem dependências externas (usa só `random`, `secrets`, `math`):

```bash
python shamir_secret_sharing.py
```

Corre 4 demonstrações:
1. Partilha de um inteiro simples
2. Partilha de um segredo textual
3. Demonstração da segurança information-theoretic
4. Aplicação a chaves quânticas

### Uso básico como módulo

```python
from shamir_secret_sharing import gerar_shares, reconstruir_segredo

segredo = 99999

# Esquema (3, 5): qualquer 3 de 5 reconstroem
shares = gerar_shares(segredo, threshold=3, n_participantes=5)

# Reconstruir com qualquer 3 shares
chave_back = reconstruir_segredo(shares[:3])
assert chave_back == segredo
```

### Com segredos textuais

```python
from shamir_secret_sharing import (
    gerar_shares, reconstruir_segredo,
    texto_para_inteiro, inteiro_para_texto
)

segredo_txt = "senha-ultra-secreta"
segredo_int = texto_para_inteiro(segredo_txt)

shares = gerar_shares(segredo_int, threshold=4, n_participantes=7)

# Reconstruir com 4 shares quaisquer
subconjunto = [shares[0], shares[2], shares[4], shares[6]]
recuperado = inteiro_para_texto(reconstruir_segredo(subconjunto))

print(recuperado)  # "senha-ultra-secreta"
```

---

## Propriedades de segurança

### Information-theoretic security

Com t-1 ou menos shares, um adversário (mesmo com poder computacional ilimitado) não consegue deduzir nada sobre o segredo. Formalmente:

```
I(segredo ; share₁, ..., shareₜ₋₁) = 0
```

A entropia mútua entre o segredo e qualquer conjunto de t-1 shares é zero.

Isto contrasta com RSA ou ECC, que são computationally secure — se tiveres um computador suficientemente poderoso (ou um computador quântico e o algoritmo de Shor), partes-os.

### Contra quê NÃO protege

- **Adversários activos**: se um participante submeter uma share falsa, a reconstrução falha silenciosamente com um resultado errado. Para isso precisas de **Verifiable Secret Sharing** (VSS) — por ex. o esquema de Feldman (1987), que adiciona commitments de Pedersen para verificar as shares.
- **Canais de comunicação inseguros**: as shares têm de ser distribuídas por canais seguros (autenticados e confidenciais). Se Eve interceptar t shares, terminou.
- **Colusão de t participantes**: se t participantes se juntarem podem reconstruir o segredo — é a definição do esquema. Para mitigar, usa-se SSS com t > metade dos participantes.

---

## O primo usado

O código usa por defeito `PRIMO_PADRAO = 2^127 - 1` (Mersenne prime M127). Isto significa que o segredo tem de ser um inteiro entre 0 e 2^127 - 2. Para segredos maiores (por ex. chaves AES-256), precisarias de um primo maior.

Primos de Mersenne (2^p - 1) são convenientes porque a aritmética modular é mais eficiente — podes substituir operações `mod p` por shifts e adições quando implementas em hardware.

Se quiseres usar um primo diferente, verifica que é realmente primo com `verificar_primo()` antes de o usar.

---

## Limitações desta implementação

1. **Sem Verifiable Secret Sharing**: shares falsas não são detectadas.
2. **Privacy amplification na PA**: a `privacy_amplification` em `qkd_simulation.py` usa SHA-256, que não é formalmente uma UHF. Para análise de segurança rigorosa usarias Toeplitz hashing.
3. **Distribuição das shares**: o código assume que as shares são distribuídas por canais seguros — não implementa o canal de comunicação.
4. **Performance**: para segredos muito grandes ou muitos participantes, as operações mod p com inteiros grandes Python ficam lentas. Para uso sério considera `sympy` ou `gmpy2`.

---

## Aplicações em QKD

SSS tem usos naturais em redes QKD:

- **Trusted relay nodes**: em redes QKD de longa distância (> 100 km), é comum usar "trusted relays" — nós intermediários que conhecem as chaves parciais. Com SSS distribuís a chave entre vários relays, exigindo quórum para reconstrução.
- **Quantum secret sharing (QSS)**: extensão quântica onde as shares são estados quânticos. O protocolo de Hillery, Bužek & Berthiaume (1999) usa estados GHZ para distribuir segredos com segurança quântica — mas isso já é outra história.
- **Chave mestra em PKI quântica**: distribuir a chave raiz de uma PKI pós-quântica entre múltiplos custodians.

---

## Referências

- Shamir, A. (1979). *How to share a secret*. Communications of the ACM, 22(11), 612–613. — o original, 2 páginas, vale a pena ler.
- Blakley, G. R. (1979). *Safeguarding cryptographic keys*. — proposta independente e simultânea, baseada em hiperplanos.
- Feldman, P. (1987). *A practical scheme for non-interactive verifiable secret sharing*. FOCS. — para VSS.
- Hillery, M., Bužek, V., & Berthiaume, A. (1999). *Quantum secret sharing*. PRA 59. — extensão quântica.
- Stinson, D. R. (2006). *Cryptography: Theory and Practice*. Cap. 12. — boa introdução matemática.
