import random
import hashlib
import math
import statistics
from collections import Counter


#  Parâmetros do canal 

class ParametrosCanal:
    """
    Agrupa os parâmetros físicos do canal quântico.
    
    Numa fibra óptica real (telecom @ 1550nm):
     - atenuação ~ 0.2 dB/km
     - eficiência dos detectores ~ 10-30%
     - dark count rate ~ 10^-5 por gate
    
    Para simular: eficiência_total = 10^(-alpha*L/10) * eta_detector
    """
    
    def __init__(self, distancia_km=50, alpha_db_per_km=0.2,
                 eficiencia_detector=0.15, dark_count_rate=1e-5,
                 taxa_erro_canal=0.02):
        
        self.distancia_km        = distancia_km
        self.alpha_db_per_km     = alpha_db_per_km
        self.eficiencia_detector = eficiencia_detector
        self.dark_count_rate     = dark_count_rate
        self.taxa_erro_canal     = taxa_erro_canal  # erros ópticos, desalinhamento, etc.
        
        # eficiência de transmissão da fibra
        perda_db = alpha_db_per_km * distancia_km
        self.transmissividade = 10 ** (-perda_db / 10)
        
        # eficiência total: fibra + detector
        self.eficiencia_total = self.transmissividade * eficiencia_detector
    
    def __repr__(self):
        return (f"Canal(d={self.distancia_km}km, "
                f"trans={self.transmissividade:.4f}, "
                f"eta_total={self.eficiencia_total:.4f}, "
                f"QBER_base={self.taxa_erro_canal*100:.1f}%)")
    
    def taxa_chave_esperada(self, taxa_emissao):
        """
        Estimativa muito simplificada da taxa de chave segura.
    
        """
        qber = self.taxa_erro_canal
        if qber >= 0.5:
            return 0.0
        h_qber = entropia_binaria(qber)
        # factor 2 porque a Eve pode ter correlações em ambos os sentidos
        taxa_raw = taxa_emissao * self.eficiencia_total
        taxa_segura = taxa_raw * max(0, 1 - 2 * h_qber)
        return taxa_segura


def entropia_binaria(p):
    """h(p) = -p*log2(p) - (1-p)*log2(1-p)"""
    if p <= 0 or p >= 1:
        return 0.0
    return -p * math.log2(p) - (1 - p) * math.log2(1 - p)


#  Canal Quântico 

class CanalQuantico:
    """
    Simula o canal de transmissão de fotões.
    
    Modela:
    1. Perdas por transmissão (fotões que não chegam)
    2. Erros óticos (rotação de polarização, etc.)
    3. Dark counts (falsos positivos nos detectores)
    """
    
    def __init__(self, params: ParametrosCanal):
        self.params = params
    
    def transmitir(self, fotoes):
        """
        Passa cada fotão pelo canal e devolve o que Bob recebe.
        
        fotoes: lista de dicts {bit, base, estado}
        
        Retorna lista de fotoes que chegaram (com possíveis erros).
        Os fotões perdidos simplesmente não aparecem na lista.
        """
        recebidos = []
        
        for i, fotao in enumerate(fotoes):
            # 1. O fotão chega? (perdas na fibra + eficiência do detector)
            if random.random() > self.params.eficiencia_total:
                # fotão perdido - na prática Bob não detecta nada nesta posição
                continue
            
            # 2. O fotão chegou. Há erro de canal?
            fotao_recebido = dict(fotao)
            fotao_recebido['indice_original'] = i
            
            if random.random() < self.params.taxa_erro_canal:
                # erro: bit flipped (rotação de polarização, etc.)
                fotao_recebido['bit_perturbado'] = 1 - fotao['bit']
            else:
                fotao_recebido['bit_perturbado'] = fotao['bit']
            
            # 3. Dark count (raro mas existe)
            # se há dark count, o bit é aleatório independentemente
            if random.random() < self.params.dark_count_rate:
                fotao_recebido['bit_perturbado'] = random.randint(0, 1)
            
            recebidos.append(fotao_recebido)
        
        return recebidos


#  Reconciliação de erros 

def cascade_simplificado(bits_alice, bits_bob, n_passagens=3):

    bits_bob_corrigidos = list(bits_bob)
    
    # estimativa de QBER para escolher tamanho de bloco
    n = len(bits_alice)
    if n == 0:
        return bits_bob_corrigidos, 0
    
    erros_corrigidos = 0
    tamanho_bloco = 8  # começa com blocos de 8
    
    for passagem in range(n_passagens):
        # embaralha os índices (excepto na 1a passagem)
        indices = list(range(n))
        if passagem > 0:
            random.shuffle(indices)
        
        # divide em blocos
        for inicio in range(0, n, tamanho_bloco):
            bloco_indices = indices[inicio:inicio + tamanho_bloco]
            if not bloco_indices:
                continue
            
            paridade_alice = sum(bits_alice[i] for i in bloco_indices) % 2
            paridade_bob   = sum(bits_bob_corrigidos[i] for i in bloco_indices) % 2
            
            if paridade_alice != paridade_bob:
                # há um número ímpar de erros neste bloco
                # bissecção para encontrar um erro
                erros_corrigidos += _bissetar_e_corrigir(
                    bits_alice, bits_bob_corrigidos, bloco_indices
                )
        
        # duplica o tamanho do bloco nas passagens seguintes
        tamanho_bloco *= 2
    
    return bits_bob_corrigidos, erros_corrigidos


def _bissetar_e_corrigir(bits_alice, bits_bob, indices):

    if len(indices) == 1:
        # encontrámos o erro
        i = indices[0]
        bits_bob[i] = bits_alice[i]  # corrige
        return 1
    
    meio = len(indices) // 2
    esquerda = indices[:meio]
    direita   = indices[meio:]
    
    par_alice_esq = sum(bits_alice[i] for i in esquerda) % 2
    par_bob_esq   = sum(bits_bob[i] for i in esquerda) % 2
    
    if par_alice_esq != par_bob_esq:
        return _bissetar_e_corrigir(bits_alice, bits_bob, esquerda)
    else:
        return _bissetar_e_corrigir(bits_alice, bits_bob, direita)


#  Privacy Amplification 

def privacy_amplification(bits, info_eve_estimada_bits, metodo='hash'):
    """
    Reduz o tamanho da chave para eliminar qualquer informação que a Eve possa ter.
    
    Aqui uso SHA-256 como aproximação não é formalmente seguro mas
    serve para demonstrar o conceito.
    
    se a Eve tem I bits de informação sobre a chave de n bits,
    comprime-se para n - I - margem_segurança bits.
    
    Se info_eve_estimada_bits >= len(bits), a chave não é segura e retorna se vazia.
    """
    n = len(bits)
    
    # quantos bits vamos tirar
    reducao = int(info_eve_estimada_bits) + 10  # +10 bits de margem
    n_final = n - reducao
    
    if n_final <= 0:
        return []
    
    # converter bits para bytes e aplicar hash
    # (numa implementação melhorada usaria Toeplitz hashing)
    byte_array = bytearray()
    for i in range(0, n, 8):
        byte_val = 0
        for j in range(8):
            if i + j < n:
                byte_val = (byte_val << 1) | bits[i + j]
        byte_array.append(byte_val)
    
    hash_bytes = hashlib.sha256(bytes(byte_array)).digest()
    
    # extrair n_final bits do hash
    bits_finais = []
    for byte in hash_bytes:
        for bit_pos in range(7, -1, -1):
            bits_finais.append((byte >> bit_pos) & 1)
            if len(bits_finais) >= n_final:
                return bits_finais
    
    return bits_finais[:n_final]


#  Sistema QKD Completo 

class SistemaQKD:
    """

    Fluxo:
    1. Alice gera bits e bases
    2. Alice prepara e envia fotões pelo canal quântico
    3. Bob mede com bases aleatórias
    4. Sifting pelo canal clássico
    5. Estimativa QBER
    6. Error correction (Cascade simplificado)
    7. Privacy amplification
    8. Chave final
    """
    
    def __init__(self, params_canal=None):
        if params_canal is None:
            params_canal = ParametrosCanal()
        self.canal = CanalQuantico(params_canal)
        self.params = params_canal
        self.log = []
    
    def _log(self, msg):
        self.log.append(msg)
        print(msg)
    
    def executar(self, n_fotoes=5000, verbose=True):
        
        self.log = []
        
        if verbose:
            self._log("=" * 65)
            self._log("  Sistema QKD - Simulação Completa")
            self._log("=" * 65)
            self._log(f"  {self.params}")
            self._log(f"  Fotões enviados: {n_fotoes}")
            self._log("")
        
        # Passo 1: Alice
        bits_alice  = [random.randint(0, 1) for _ in range(n_fotoes)]
        bases_alice = [random.choice(['R', 'D']) for _ in range(n_fotoes)]
        
        fotoes = [
            {'bit': b, 'base': base, 'indice': i}
            for i, (b, base) in enumerate(zip(bits_alice, bases_alice))
        ]
        
        # Passo 2: Canal quântico
        fotoes_recebidos = self.canal.transmitir(fotoes)
        taxa_chegada = len(fotoes_recebidos) / n_fotoes
        
        if verbose:
            self._log(f"[Canal] Fotões recebidos: {len(fotoes_recebidos)}/{n_fotoes} ({taxa_chegada*100:.1f}%)")
        
        if not fotoes_recebidos:
            self._log("[ERRO] Nenhum fotão chegou. Canal demasiado ruidoso.")
            return None, None
        
        # Passo 3: Bob mede
        bases_bob = [random.choice(['R', 'D']) for _ in fotoes_recebidos]
        
        bits_bob_medidos = []
        for fotao, base_bob in zip(fotoes_recebidos, bases_bob):
            bit_canal = fotao['bit_perturbado']
            base_original = fotao['base']
            
            if base_bob == base_original:
                # base certa: resultado determinístico (dado o que chegou)
                bits_bob_medidos.append(bit_canal)
            else:
                # base errada: resultado aleatório
                bits_bob_medidos.append(random.randint(0, 1))
        
        # Passo 4: Sifting
        indices_chegados = [f['indice'] for f in fotoes_recebidos]
        bases_alice_recebidas = [bases_alice[i] for i in indices_chegados]
        
        indices_sifted_local = [
            i for i, (ba, bb) in enumerate(zip(bases_alice_recebidas, bases_bob))
            if ba == bb
        ]
        
        bits_alice_sifted = [bits_alice[indices_chegados[i]] for i in indices_sifted_local]
        bits_bob_sifted   = [bits_bob_medidos[i] for i in indices_sifted_local]
        
        n_sifted = len(bits_alice_sifted)
        
        if verbose:
            self._log(f"[Sifting] Bits após sifting: {n_sifted}")
        
        if n_sifted < 50:
            self._log("[AVISO] Poucos bits após sifting. Aumentar n_fotoes.")
            return None, None
        
        # Passo 5: QBER
        n_teste = max(20, n_sifted // 5)
        idx_teste = random.sample(range(n_sifted), n_teste)
        idx_chave = [i for i in range(n_sifted) if i not in set(idx_teste)]
        
        erros_teste = sum(
            1 for i in idx_teste
            if bits_alice_sifted[i] != bits_bob_sifted[i]
        )
        qber = erros_teste / n_teste
        
        if verbose:
            self._log(f"[QBER] {qber*100:.2f}%  (threshold: 11%)")
        
        if qber > 0.11:
            self._log("[ALERTA] QBER > 11%. Possível Eve. A abortar.")
            return None, None
        
        bits_alice_chave = [bits_alice_sifted[i] for i in idx_chave]
        bits_bob_chave   = [bits_bob_sifted[i] for i in idx_chave]
        
        # Passo 6: Error correction
        bits_bob_corrigidos, n_corrigidos = cascade_simplificado(
            bits_alice_chave, bits_bob_chave
        )
        
        if verbose:
            self._log(f"[Reconciliação] Erros corrigidos: {n_corrigidos}")
        
        # Passo 7: Privacy amplification
        # info de Eve estimada: qber * n_chave (upper bound grosseiro)
        info_eve = qber * len(bits_alice_chave) * entropia_binaria(qber)
        
        chave_alice_final = privacy_amplification(bits_alice_chave, info_eve)
        chave_bob_final   = privacy_amplification(bits_bob_corrigidos, info_eve)
        
        if verbose:
            self._log(f"[PA] Bits antes: {len(bits_alice_chave)}, depois: {len(chave_alice_final)}")
            self._log(f"[PA] Info Eve estimada: {info_eve:.1f} bits")
        
        # Verificação final
        if chave_alice_final == chave_bob_final:
            if verbose:
                self._log(f"\n[OK] Chave gerada com sucesso!")
                self._log(f"  Comprimento: {len(chave_alice_final)} bits")
                self._log(f"  Taxa efectiva: {len(chave_alice_final)/n_fotoes*100:.3f}% dos fotões")
        else:
            erros_finais = sum(a != b for a, b in zip(chave_alice_final, chave_bob_final))
            if verbose:
                self._log(f"[AVISO] Chaves diferem em {erros_finais} bits (reconciliação incompleta)")
        
        return chave_alice_final, chave_bob_final


#  Análise de distância 

def analisar_alcance(distancias=[10, 25, 50, 75, 100, 150], n_fotoes=10000):
    """
    Analisa como a taxa de chave e o QBER variam com a distância.
    """
    print("\n" + "=" * 65)
    print("  Análise de Alcance - QKD em Fibra Óptica")
    print("=" * 65)
    print(f"  {'Distância':>10}  {'Transmis.':>10}  {'Eta total':>10}  {'Taxa chave (est.)':>18}")
    print("  " + "-" * 55)
    
    taxa_emissao = 1e9  # 1 GHz (fotões por segundo, típico em QKD)
    
    for d in distancias:
        params = ParametrosCanal(distancia_km=d)
        taxa = params.taxa_chave_esperada(taxa_emissao)
        print(f"  {d:>8} km  {params.transmissividade:>10.5f}  "
              f"{params.eficiencia_total:>10.6f}  {taxa:>16.0f} bps")
    
    print()


if __name__ == '__main__':
    random.seed(7)
    
    # Simulação principal - canal de 50km
    # A 50km com eta_total ~1.5%, precisa se de muitos fotões para ter bits suficientes.
    # Regra prática: n_fotoes > 5000 / eta_total. Aqui eta_total = 0.015, logo ~330k.
    # Usamos 120k como compromisso razoável (rápido + bits suficientes).
    params = ParametrosCanal(
        distancia_km=50,
        alpha_db_per_km=0.2,
        eficiencia_detector=0.15,
        taxa_erro_canal=0.03
    )
    
    sistema = SistemaQKD(params)
    chave_a, chave_b = sistema.executar(n_fotoes=120_000, verbose=True)
    
    # Análise de alcance
    analisar_alcance()
