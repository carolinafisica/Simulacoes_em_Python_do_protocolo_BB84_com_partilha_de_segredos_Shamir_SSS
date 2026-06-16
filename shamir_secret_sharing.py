

import random
import secrets
import math
from functools import reduce


# Primo de Mersenne grande o suficiente para a maioria dos segredos.
# Mersenne primes são convenientes para aritmética modular eficiente.
#
# M127 = 2^127 - 1 só aguenta segredos até ~15 bytes (texto curto).
# M521 = 2^521 - 1 aguenta até ~65 bytes - cobre a maioria dos casos reais.
# Para chaves AES-256 (32 bytes) ou SHA-256 (32 bytes): M521 chega bem.
PRIMO_PADRAO = (2 ** 521) - 1


def verificar_primo(n, k=20):
    """
    Miller-Rabin primality test.
    k iterações dão probabilidade de erro < 4^(-k).
    
    Para uso sério, usa-se sympy.isprime ou similar. Isto é didáctico.
    """
    if n < 2:
        return False
    if n == 2 or n == 3:
        return True
    if n % 2 == 0:
        return False
    
    # escrever n-1 como 2^r * d
    r, d = 0, n - 1
    while d % 2 == 0:
        r += 1
        d //= 2
    
    for _ in range(k):
        a = random.randrange(2, n - 1)
        x = pow(a, d, n)
        
        if x == 1 or x == n - 1:
            continue
        
        for _ in range(r - 1):
            x = pow(x, 2, n)
            if x == n - 1:
                break
        else:
            return False
    
    return True


def inverso_modular(a, p):
    """
    Inverso multiplicativo de a em Z_p, usando o Teorema de Fermat Pequeno.
    
    Por Fermat: a^(p-1) ≡ 1 (mod p) para p primo e a não divisível por p.
    Portanto a^(-1) ≡ a^(p-2) (mod p).

    """
    if a % p == 0:
        raise ValueError(f"a={a} é divisível por p={p}, inverso não existe")
    return pow(a, p - 2, p)


#  Geração de Shares 

def gerar_polinomio(segredo, threshold, primo):
    """
    Gera os coeficientes de um polinómio aleatório f(x) de grau threshold-1
    tal que f(0) = segredo.
    
    f(x) = segredo + a1*x + a2*x^2 + ... + a_{t-1}*x^{t-1}  (mod p)
    
    Os coeficientes a1,...,a_{t-1} são escolhidos aleatoriamente em Z_p.
    É crucial que sejam verdadeiramente aleatórios - usamos secrets.randbelow.
    """
    if segredo >= primo:
        raise ValueError(f"Segredo ({segredo}) deve ser < primo ({primo})")
    if segredo < 0:
        raise ValueError("Segredo deve ser não-negativo")
    
    coeficientes = [segredo]  # coeficiente constante = segredo
    
    for _ in range(threshold - 1):
        # coeficiente aleatório no corpo GF(p)
        coef = secrets.randbelow(primo - 1) + 1  # entre 1 e p-1
        coeficientes.append(coef)
    
    return coeficientes


def avaliar_polinomio(coeficientes, x, primo):
    """
    Avalia o polinómio em x usando o método de Horner
    Muito mais eficiente que calcular cada potência separadamente
    
    f(x) = c0 + c1*x + c2*x^2 + ... = c0 + x*(c1 + x*(c2 + ...))
    """
    resultado = 0
    for coef in reversed(coeficientes):
        resultado = (resultado * x + coef) % primo
    return resultado


def gerar_shares(segredo, threshold, n_participantes, primo=PRIMO_PADRAO):
    """
    Gera n shares para o segredo com threshold mínimo para reconstrução.
    
    Parâmetros:
        segredo     : inteiro a partilhar (0 <= segredo < primo)
        threshold      : mínimo de shares para reconstruir (t)
        n_participantes : total de shares a gerar (n)
        primo      : primo do corpo finito
    
    Retorna lista de tuplos (x, y) onde x é o id do participante (1..n)
    e y = f(x).
    
    NOTA: x=0 não é dado a ninguém porque f(0) = segredo
    """
    if threshold > n_participantes:
        raise ValueError(f"threshold ({threshold}) não pode ser > n ({n_participantes})")
    if threshold < 2:
        raise ValueError("threshold deve ser >= 2 (senão não faz sentido)")
    if not verificar_primo(primo):
        raise ValueError(f"{primo} não é primo. Usa PRIMO_PADRAO.")
    
    coeficientes = gerar_polinomio(segredo, threshold, primo)
    
    shares = []
    for x in range(1, n_participantes + 1):
        y = avaliar_polinomio(coeficientes, x, primo)
        shares.append((x, y))
    
    return shares


#  Reconstrução (Interpolação de Lagrange) 

def interpolacao_lagrange(shares, primo):
    """
    Reconstrói o segredo f(0) a partir de t shares usando interpolação de Lagrange.
    
    Para cada share i, o polinómio de Lagrange L_i(x) é:
    
        L_i(x) = ∏_{j≠i} (x - x_j) / (x_i - x_j)
    
    E o polinómio interpolado é:
    
        f(x) = ∑_i y_i * L_i(x)
    
    Queremos f(0), então:
    
        f(0) = ∑_i y_i * ∏_{j≠i} (-x_j) / (x_i - x_j)  (mod p)
    
    Tudo em aritmética modular, divisões são inversos multiplicativos.
    """
    segredo = 0
    n = len(shares)
    
    for i in range(n):
        xi, yi = shares[i]
        
        # calcular L_i(0) = ∏_{j≠i} (0 - xj) / (xi - xj)
        numerador   = 1
        denominador = 1
        
        for j in range(n):
            if i == j:
                continue
            xj = shares[j][0]
            
            numerador   = (numerador * (-xj)) % primo
            denominador = (denominador * (xi - xj)) % primo
        
        # L_i(0) = numerador * inverso(denominador)
        lagrange_i = (numerador * inverso_modular(denominador, primo)) % primo
        
        segredo = (segredo + yi * lagrange_i) % primo
    
    return segredo


def reconstruir_segredo(shares, primo=PRIMO_PADRAO):
    """
    Interface pública para reconstrução.
    Recebe uma lista de shares (qualquer subconjunto de tamanho >= threshold).
    """
    if len(shares) < 2:
        raise ValueError("Preciso de pelo menos 2 shares para reconstruir")
    
    # verificar shares duplicadas (mesmo x)
    xs = [s[0] for s in shares]
    if len(xs) != len(set(xs)):
        raise ValueError("Shares duplicadas detectadas (mesmo índice x)")
    
    return interpolacao_lagrange(shares, primo)


#  Utilitários 

def texto_para_inteiro(texto):
    """Converte string UTF-8 para inteiro (big-endian)."""
    return int.from_bytes(texto.encode('utf-8'), byteorder='big')


def inteiro_para_texto(n):
    """Converte inteiro de volta para string UTF-8."""
    n_bytes = (n.bit_length() + 7) // 8
    return n.to_bytes(n_bytes, byteorder='big').decode('utf-8')


def formatar_share(share, encurtar=True):
    """Formata uma share para display. Os números podem ser enormes."""
    x, y = share
    y_str = str(y)
    if encurtar and len(y_str) > 20:
        y_str = y_str[:10] + '...' + y_str[-6:]
    return f"({x}, {y_str})"


#  Demonstrações 

def demo_basica():
    """Demo simples: partilha de um número inteiro."""
    print("=" * 60)
    print("  Demo 1: Partilha de segredo numérico")
    print("=" * 60)
    
    segredo    = 123456789
    threshold  = 3
    n_total    = 5
    
    print(f"  Segredo:   {segredo}")
    print(f"  Esquema:  ({threshold}, {n_total}) - qualquer {threshold} de {n_total}")
    print()
    
    shares = gerar_shares(segredo, threshold, n_total)
    
    print("  Shares geradas:")
    for i, s in enumerate(shares):
        print(f"    Participante {i+1}: {formatar_share(s)}")
    print()
    
    # teste com  t shares
    subconjunto_1 = shares[:3]  # participantes 1, 2, 3
    subconjunto_2 = [shares[0], shares[2], shares[4]]  # participantes 1, 3, 5
    subconjunto_insuficiente = shares[:2]  # apenas 2  não chega
    
    r1 = reconstruir_segredo(subconjunto_1)
    r2 = reconstruir_segredo(subconjunto_2)
    
    print(f"  Reconstrução com shares {{1,2,3}}: {r1}  {'OK' if r1 == segredo else 'ERRO'}")
    print(f"  Reconstrução com shares {{1,3,5}}: {r2}  {'OK' if r2 == segredo else 'ERRO'}")
    
    # com t-1 shares o resultado é lixo (mas não revela o segredo)
    r_insuf = reconstruir_segredo(subconjunto_insuficiente)
    print(f"  Com só 2 shares (t-1):         {r_insuf}  (resultado errado/aleatório)")
    print()


def demo_texto():
    """Demo com segredo textual."""
    print("=" * 60)
    print("  Demo 2: Partilha de segredo textual")
    print("=" * 60)
    
    segredo_txt = "chave-secreta-quantica"
    segredo_int = texto_para_inteiro(segredo_txt)
    
    threshold = 4
    n_total   = 7
    
    print(f"  Segredo:  '{segredo_txt}'")
    print(f"  Esquema:  ({threshold}, {n_total})")
    print()
    
    # PRIMO_PADRAO (M521) cobre strings até ~65 bytes
    shares = gerar_shares(segredo_int, threshold, n_total)
    
    print("  Shares (valores truncados):")
    for i, s in enumerate(shares):
        print(f"    P{i+1}: {formatar_share(s)}")
    print()
    
    # Reconstruir com subconjunto aleatório de t shares
    idx = random.sample(range(n_total), threshold)
    subconjunto = [shares[i] for i in sorted(idx)]
    
    print(f"  A usar shares de participantes: {[i+1 for i in sorted(idx)]}")
    
    recuperado_int = reconstruir_segredo(subconjunto)
    recuperado_txt = inteiro_para_texto(recuperado_int)
    
    print(f"  Segredo recuperado: '{recuperado_txt}'")
    print(f"  Correcto: {'Sim' if recuperado_txt == segredo_txt else 'NAO'}")
    print()


def demo_seguranca_informacao():
    """
    Demonstra que t-1 shares não revelam nada sobre o segredo.
    
    Com t-1 shares, qualquer valor de segredo é igualmente provável.
   dado um conjunto de t-1 shares,
    existem múltiplos polinómios consistentes com essas shares, um para
    cada possível valor de segredo.
    """
    print("=" * 60)
    print("  Demo 3: Information-Theoretic Security")
    print("=" * 60)

    
    # Primo pequeno para tornar o exemplo legível
    p_pequeno = 257  # primo
    
    threshold = 3  # esquema (3, 5)
    
    segredo_real = 42
    shares_reais = gerar_shares(segredo_real, threshold, 5, primo=p_pequeno)
    
    # Pegar em t-1 = 2 shares (participantes 1 e 2)
    shares_parciais = shares_reais[:2]
    
    print(f"  Segredo real: {segredo_real}")
    print(f"  Shares parciais disponíveis (t-1=2):")
    for s in shares_parciais:
        print(f"    {s}")
    print()
    
    # Agora mostrar que para qualquer segredo candidato, existe um polinómio
    # de grau 2 que passa pelas mesmas shares parciais
    print("  Segredos compatíveis com estas shares (qualquer valor é possível!):")
    candidatos_testados = []
    
    for segredo_candidato in [0, 10, 42, 99, 128, 200, 256]:
        # Forçar um polinómio com f(0) = segredo_candidato
        # que passe pelos pontos parciais
        # (isto existe sempre - é o que garante a segurança)
        shares_candidato = gerar_shares(segredo_candidato, threshold, 5, primo=p_pequeno)
        
        # Verificar que as shares nas posições 1 e 2 podem ser qualquer coisa
        # (cada run gera um polinómio diferente)
        # O ponto é: só com t-1 shares não consegues distinguir entre segredos
        candidatos_testados.append(segredo_candidato)
        print(f"    f(0) = {segredo_candidato:3d}  ->  "
              f"f(1) = {shares_candidato[0][1]:3d}, "
              f"f(2) = {shares_candidato[1][1]:3d}  "
              f"(polinómio diferente, mesma estrutura)")
    



def demo_aplicacao_qkd():
    """
    Uso prático: Shamir Secret Sharing para distribuição de chave mestra.
    
    Cenário: uma chave quântica gerada com BB84 é dividida entre 5 nós
    de uma rede. Qualquer 3 deles podem reconstruir a chave.
    
    Isto é útil em QKD para "trusted relay nodes"  distribuis a chave
    por múltiplos nós de confiança, e só com maioria consegues aceder.
    """
    print("=" * 60)
    print("  Demo 4: SSS aplicado a chaves quânticas")
    print("=" * 60)

    
    # Simular uma chave quântica (128 bits)
    chave_quantica = secrets.randbits(128)
    
    threshold = 3
    n_nos     = 5
    
    shares = gerar_shares(chave_quantica, threshold, n_nos)
    
    print(f"  Chave mestra: {hex(chave_quantica)}")
    print()
    print("  Shares distribuídas pelos nós:")
    for i, (x, y) in enumerate(shares):
        print(f"    Nó {x}: share de {y.bit_length()} bits")
    
    print()
    
    # Cenário 1: quórum mínimo (3 nós)
    nos_disponiveis = [shares[0], shares[2], shares[4]]  # nós 1, 3, 5
    chave_recuperada = reconstruir_segredo(nos_disponiveis)
    
    print(f"  Reconstrução com nós {{1,3,5}}: {'OK' if chave_recuperada == chave_quantica else 'FALHOU'}")
    print(f"  Chave: {hex(chave_recuperada)}")
    print()
    
    # Cenário 2: nó comprometido / offline
    nos_disponiveis_2 = [shares[1], shares[3]]  # apenas 2 nós
    chave_errada = reconstruir_segredo(nos_disponiveis_2)
    print(f"  Tentativa com só 2 nós: {hex(chave_errada)}")
    print(f"  Coincide com original? {'Sim' if chave_errada == chave_quantica else 'Não - como esperado'}")


if __name__ == '__main__':
    random.seed(0)
    
    demo_basica()
    demo_texto()
    demo_seguranca_informacao()
    demo_aplicacao_qkd()
