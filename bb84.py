import random
import math


# As duas bases do BB84
# Base rectilinear: |0>, |1>  (horizontal/vertical)
# Base diagonal:    |+>, |->  (45°/135°)
RECTILINEAR = 'R'
DIAGONAL    = 'D'


def gerar_bits_aleatorios(n):
    """Gera n bits aleatórios"""
    return [random.randint(0, 1) for _ in range(n)]


def gerar_bases_aleatorias(n):
    """Cada fotão é preparado/medido numa base aleatória"""
    return [random.choice([RECTILINEAR, DIAGONAL]) for _ in range(n)]


def codificar_qubit(bit, base):
    """
    Mapeia bit + base para o estado do qubit.

    """
    if base == RECTILINEAR:
        return '|0>' if bit == 0 else '|1>'
    else:  # DIAGONAL
        return '|+>' if bit == 0 else '|->'


def medir_qubit(estado, base):
    """
    Simula a medição de um qubit numa dada base.
    
    Se a base de medição coincide com a de preparação -> resultado determinístico
    Se não coincide -> resultado 50/50 (colapso para base errada)
    
    """
    # Descobrir a base original do estado
    if estado in ['|0>', '|1>']:
        base_original = RECTILINEAR
    else:
        base_original = DIAGONAL
    
    if base == base_original:
        # Bases iguais: medição correcta, resultado determinístico
        if estado in ['|0>', '|+>']:
            return 0
        else:
            return 1
    else:
        # Bases diferentes: o qubit colapsa - resultado aleatório
        # Probabilidade 1/2 para cada resultado (Born rule)
        return random.randint(0, 1)


def reconciliar_bases(bases_alice, bases_bob):
    """
    Sifting: Alice e Bob comparam as bases pelo canal público e ficam
    apenas com as posições onde coincidiram.
    
    Este passo é feito num canal autenticado mas público apenas revela informação sobre as bases.
    """
    indices_ok = []
    for i in range(len(bases_alice)):
        if bases_alice[i] == bases_bob[i]:
            indices_ok.append(i)
    return indices_ok


def estimar_qber(bits_alice, bits_bob, indices, fracao_teste=0.2):
    """
    QBER - Quantum Bit Error Rate
    
    Alice e Bob revelam uma fração dos bits da chave sifted para estimar
    os erros. Se o QBER > ~11% (threshold de segurança para BB84), 
    assumem que há a Eve a escutar e abortam.
    
   os bits usados para testar são descartados depois!
    """
    if len(indices) == 0:
        return 0.0, [], []
    
    n_teste = max(1, int(len(indices) * fracao_teste))
    indices_teste = random.sample(indices, n_teste)
    indices_chave = [i for i in indices if i not in indices_teste]
    
    erros = 0
    for i in indices_teste:
        if bits_alice[i] != bits_bob[i]:
            erros += 1
    
    qber = erros / n_teste if n_teste > 0 else 0.0
    return qber, indices_chave, indices_teste


def extrair_chave(bits, indices):
    """Extrai os bits finais da chave para as posições válidas."""
    return [bits[i] for i in indices]


def simular_eve(estados_alice, bases_eve):
    """
    Simula um adversário passivo (intercept-resend attack).
    
    A Eve interceta os fotões, mede com as suas bases aleatórias,
    e reencaminha o resultado para Bob. Como a Eve não sabe as bases
    da Alice, vai introduzir erros sempre que as bases não coincidem.
    
    No pior caso introduz um QBER de 25% (quando a Eve erra 50% das bases
    e em metade dessas o resultado é errado -> 0.5 * 0.5 = 0.25).
    """
    bits_eve = []
    estados_reenviados = []
    
    for estado, base in zip(estados_alice, bases_eve):
        bit_medido = medir_qubit(estado, base)
        bits_eve.append(bit_medido)
        # Eve recria o fotão com o que mediu - mas pode ter colapsado!
        estado_reenviado = codificar_qubit(bit_medido, base)
        estados_reenviados.append(estado_reenviado)
    
    return bits_eve, estados_reenviados


def bits_para_hex(bits):
    """Converte lista de bits para string hex. para ver a chave."""
    if not bits:
        return ''
    # padding para múltiplo de 4
    while len(bits) % 4 != 0:
        bits = [0] + bits
    
    resultado = ''
    for i in range(0, len(bits), 4):
        nibble = bits[i]*8 + bits[i+1]*4 + bits[i+2]*2 + bits[i+3]
        resultado += format(nibble, 'X')
    return resultado


def protocolo_bb84(n_fotoes=1000, com_eve=False, verbose=True):
    """
    
    Parâmetros:
        n_fotoes  : número de fotões enviados (quanto mais, melhor a chave)
        com_eve   : se True, simula um adversário a interceptar
        verbose   : imprime o que está a acontecer
    
    """
    
    if verbose:
        print("=" * 60)
        print("  Protocolo BB84")
        print("=" * 60)
        print(f"  Número de fotões enviados: {n_fotoes}")
        print(f"  Adversário ativo: {'Sim (Eve)' if com_eve else 'Não'}")
        print()
    
    # --- Passo 1: Alice prepara os fotões ---
    bits_alice  = gerar_bits_aleatorios(n_fotoes)
    bases_alice = gerar_bases_aleatorias(n_fotoes)
    
    estados = [codificar_qubit(b, base) for b, base in zip(bits_alice, bases_alice)]
    
    if verbose:
        print("[Alice] Bits e bases gerados.")
        print(f"  Primeiros 10 bits:  {bits_alice[:10]}")
        print(f"  Primeiras 10 bases: {bases_alice[:10]}")
        print()
    
    # --- Passo 2 (opcional): a Eve interceta ---
    if com_eve:
        bases_eve = gerar_bases_aleatorias(n_fotoes)
        bits_eve, estados = simular_eve(estados, bases_eve)
        if verbose:
            print("[Eve] A intercptar fotões com bases aleatórias...")
            # quantas bases aEve acertou
            acertos_eve = sum(1 for a, e in zip(bases_alice, bases_eve) if a == e)
            print(f"  A Eve acertou {acertos_eve}/{n_fotoes} bases ({100*acertos_eve/n_fotoes:.1f}%)")
            print()
    
    # --- Passo 3: Bob mede com bases aleatórias ---
    bases_bob = gerar_bases_aleatorias(n_fotoes)
    bits_bob  = [medir_qubit(estado, base) for estado, base in zip(estados, bases_bob)]
    
    if verbose:
        print("[Bob] Fotões medidos com bases aleatórias.")
        print()
    
    # --- Passo 4: Sifting (canal público) ---
    indices_sifted = reconciliar_bases(bases_alice, bases_bob)
    
    if verbose:
        taxa_sifting = len(indices_sifted) / n_fotoes * 100
        print(f"[Sifting] Bases coincidentes: {len(indices_sifted)}/{n_fotoes} ({taxa_sifting:.1f}%)")
        print(f"  (Esperado ~50% - cada um escolhe independentemente)")
        print()
    
    # --- Passo 5: Estimativa do QBER ---
    qber, indices_chave, indices_teste = estimar_qber(bits_alice, bits_bob, indices_sifted)
    
    threshold_qber = 0.11  # ~11% para BB84 com ataques individuais
    
    if verbose:
        print(f"[QBER] Taxa de erro estimada: {qber*100:.2f}%")
        print(f"  Threshold de segurança: {threshold_qber*100:.1f}%")
        print(f"  Bits usados no teste (descartados): {len(indices_teste)}")
        print(f"  Bits restantes para a chave: {len(indices_chave)}")
        print()
    
    if qber > threshold_qber:
        if verbose:
            print(f"[ALERTA] QBER demasiado alto! ({qber*100:.2f}% > {threshold_qber*100:.1f}%)")
            print("  Possível presença da Eve. A abortar o protocolo.")
        return None, None, qber
    
    # --- Passo 6: Extracção da chave ---
    chave_alice = extrair_chave(bits_alice, indices_chave)
    chave_bob   = extrair_chave(bits_bob, indices_chave)
    
    # verificação final (só para debug - na prática Alice e Bob não comparam a chave!)
    coincidencias = sum(1 for a, b in zip(chave_alice, chave_bob) if a == b)
    
    if verbose:
        print(f"[Chave] Comprimento final: {len(chave_alice)} bits")
        print(f"  Coincidências Alice-Bob: {coincidencias}/{len(chave_alice)}")
        if len(chave_alice) > 0:
            print(f"  Chave Alice (hex): {bits_para_hex(chave_alice[:32])}")
            print(f"  Chave Bob   (hex): {bits_para_hex(chave_bob[:32])}")
        print()
        
        if chave_alice == chave_bob:
            print("[OK] Chaves idênticas. Protocolo OK")
        else:
            print("[ERRO] Chaves divergem!")
    
    return chave_alice, chave_bob, qber


def comparar_cenarios():
    """
    Compara o protocolo com e sem Eve.
    Útil para ver o efeito do QBER.
    """
    print("\n" + "=" * 60)
    print("  Cenário 1: Sem a Eve")
    print("=" * 60)
    chave_a, chave_b, qber1 = protocolo_bb84(n_fotoes=2000, com_eve=False, verbose=True)
    
    print("\n" + "=" * 60)
    print("  Cenário 2: Com a Eve (intercept-resend)")
    print("=" * 60)
    chave_a2, chave_b2, qber2 = protocolo_bb84(n_fotoes=2000, com_eve=True, verbose=True)
    
    print("\n" + "=" * 60)
    print("  Resumo")
    print("=" * 60)
    print(f"  QBER sem a Eve: {qber1*100:.2f}%  (ruído de canal, devia ser ~0%)")
    print(f"  QBER com a Eve: {qber2*100:.2f}%  (a Eve introduz ~25% de erro)")


if __name__ == '__main__':
    random.seed(42)  # para reprodutibilidade nos testes
    comparar_cenarios()
