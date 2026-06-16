# Simulação de Distribuição de Chaves Quânticas (QKD)


Este ficheiro é uma camada por cima do BB84. Enquanto `bb84.py` implementa o protocolo num canal ideal, aqui modela-se um sistema QKD mais próximo do real:

- Canal óptico com **perdas físicas** (atenuação em fibra)
- **Ruído de canal** (erros de alinhamento, despolarização, etc.)
- **Dark counts** nos detectores (falsos positivos)
- **Error reconciliation** simplificada (versão do algoritmo Cascade)
- **Privacy amplification** via hashing


---

## Modelo do canal

### Perdas em fibra

A transmissividade de uma fibra de comprimento L e atenuação α (dB/km) é:

```
T = 10^(-α·L / 10)
```

Para fibra telecom a 1550 nm: α ≈ 0.2 dB/km. A 50 km isso dá T ≈ 0.001 — ou seja, 99.9% dos fotões perdem-se.

A eficiência total (fibra + detector) é:
```
η_total = T × η_detector
```

Com detectores SPD comerciais: η_detector ≈ 10-25%.

### Dark counts

Os detectores SPD têm uma taxa de contagens escuras (dark count rate, DCR) da ordem de 10⁻⁵ a 10⁻⁶ por gate. Relevantes quando η_total é baixo.

### Taxa de chave segura (estimativa)

Uma estimativa simplificada (Shor-Preskill, sem ataques colectivos):

```
R_key ≈ R_raw × (1 - 2·h(QBER))
```

onde h(p) = -p·log₂(p) - (1-p)·log₂(1-p) é a entropia binária. Para QBER = 0% temos R_key = R_raw. Para QBER = 11% temos R_key → 0.

---

## Error Reconciliation 

O Cascade é o algoritmo padrão de reconciliação de informação em QKD. A ideia:

1. Dividir os bits em blocos de tamanho k
2. Comparar as paridades pelo canal público
3. Se as paridades diferem, usar bissecção para encontrar o erro
4. Repetir com blocos maiores e índices baralhados

Esta implementação tem 3 passagens com tamanho de bloco {8, 16, 32}. O Cascade real usa 4+ passagens e é adaptativo ao QBER estimado.

**Custo**: cada paridade revelada ao canal público "gasta" 1 bit de entropia da chave — daí a necessidade de PA depois.

---

## Privacy Amplification

Depois da reconciliação, a Alice e o Bob têm bits idênticos mas a Eve pode ter recolhido alguma informação durante a transmissão (e durante a reconciliação).

A PA resolve isto: comprimem a chave usando uma **Universal Hash Function**, de forma que qualquer informação parcial da Eve é apagada.

Formalmente: se a Eve tem I bits de informação sobre n bits de chave, aplicamos uma função de hashing que mapeia n bits para n - I - Δ bits, onde Δ é uma margem de segurança.

Nesta implementação uso SHA-256 como aproximação. A implementação correcta usa **Toeplitz hashing** (matrizes de Toeplitz aleatórias), que é universalmente hash e eficiente. Referência: Wegman & Carter (1981).

---

## Limitações desta simulação

1. **Sem ataques colectivos**: o modelo de Eve é simplista (intercept-resend). Ataques mais sofisticados (por ex. photon number splitting attacks em weak coherent pulses) não estão modelados.
2. **WCP vs single photon**: QKD real usa maioritariamente weak coherent pulses (laser atenuado), não fontes de fotão único. Isso abre vulnerabilidades ao PNS attack, que o protocolo BB84+decoy mitiga.
3. **Privacy amplification aproximada**: SHA-256 não é uma universal hash function formal. Para análise de segurança rigorosa precisas de Toeplitz hashing.
4. **Sem autenticação**: o canal clássico deve ser autenticado (por ex. com Wegman-Carter MACs). Sem isso, Eve pode fazer man-in-the-middle no canal clássico.

---

## Referências

- Gisin, N. et al. (2002). *Quantum cryptography*. Rev. Mod. Phys. 74.
- Brassard, G., & Salvail, L. (1994). *Secret-key reconciliation by public discussion*. EUROCRYPT.
- Bennett, C. H. et al. (1995). *Generalized privacy amplification*. IEEE Trans. Inf. Theory.
- Scarani, V. et al. (2009). *The security of practical quantum key distribution*. Rev. Mod. Phys. 81.
- Lo, H.-K., & Preskill, J. (2007). *Security of quantum key distribution using weak coherent states*. Quant. Inf. Comput.
