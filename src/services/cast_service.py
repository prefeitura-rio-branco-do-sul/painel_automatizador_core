import http.client
import re
import socket
import threading
import time
from core.src.core.logger import log

class CastService:
    """
    Serviço genérico de descoberta mDNS e espelhamento Google Cast (CDP).
    Compatível com qualquer painel web (IDS Saúde, Gesuas, etc.).
    """
    _cached_cast_devices: list[str] | None = None

    @staticmethod
    def get_local_ipv4_addresses() -> list[str]:
        """
        Retorna todos os endereços IPv4 ativos das interfaces de rede da máquina.
        """
        ips = []
        try:
            ips = [ip for ip in socket.gethostbyname_ex(socket.gethostname())[2] if not ip.startswith("127.")]
        except Exception:
            pass
        if not ips:
            ips = ["0.0.0.0"]
        return ips

    @staticmethod
    def relay_mdns_for_chrome(duration_sec: float = 2.5):
        """
        Envia consultas mDNS (_googlecast._tcp.local) em todas as interfaces físicas e retransmite
        as respostas unicast para o grupo multicast 224.0.0.251:5353, acelerando a detecção pelo Chrome
        em máquinas com múltiplos adaptadores de rede (ex: Hyper-V / WSL).
        """
        mcast_grp = "224.0.0.251"
        mcast_port = 5353
        query_qu = b"\x00\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00\x0b_googlecast\x04_tcp\x05local\x00\x00\x0c\x80\x01"
        query_qm = b"\x00\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00\x0b_googlecast\x04_tcp\x05local\x00\x00\x0c\x00\x01"

        ips = CastService.get_local_ipv4_addresses()
        end_time = time.time() + duration_sec

        while time.time() < end_time:
            for ip in ips:
                try:
                    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
                    s.bind((ip, 0))
                    if ip != "0.0.0.0":
                        s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
                    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_LOOP, 1)
                    s.settimeout(0.12)
                    s.sendto(query_qu, (mcast_grp, mcast_port))
                    s.sendto(query_qm, (mcast_grp, mcast_port))
                    while True:
                        try:
                            data, _ = s.recvfrom(4096)
                            s.sendto(data, (mcast_grp, mcast_port))
                        except socket.timeout:
                            break
                    s.close()
                except Exception:
                    pass
            time.sleep(0.15)

    @staticmethod
    def fetch_cast_devices(force_scan: bool = False, timeout: float = 0.6) -> list[str]:
        """
        Descobre instantaneamente TVs / dispositivos Google Cast na rede local via pacotes UDP mDNS
        (_googlecast._tcp.local) em todas as interfaces de rede, sem precisar inicializar o navegador.

        Args:
            force_scan (bool): Se True, ignora o cache em memória e faz nova consulta mDNS.
            timeout (float): Tempo máximo de escuta em segundos (padrão: 0.6s).

        Returns:
            list[str]: Lista de nomes amigáveis (fn) das TVs encontradas.
        """
        if not force_scan and CastService._cached_cast_devices is not None:
            return CastService._cached_cast_devices

        t0 = time.time()
        mcast_grp = "224.0.0.251"
        mcast_port = 5353
        query_qu = b"\x00\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00\x0b_googlecast\x04_tcp\x05local\x00\x00\x0c\x80\x01"
        query_qm = b"\x00\x00\x00\x00\x00\x01\x00\x00\x00\x00\x00\x00\x0b_googlecast\x04_tcp\x05local\x00\x00\x0c\x00\x01"

        ips = CastService.get_local_ipv4_addresses()
        socks: list[socket.socket] = []

        for ip in ips:
            try:
                s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM, socket.IPPROTO_UDP)
                s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind((ip, 0))
                if ip != "0.0.0.0":
                    s.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_IF, socket.inet_aton(ip))
                s.setblocking(False)
                s.sendto(query_qu, (mcast_grp, mcast_port))
                s.sendto(query_qm, (mcast_grp, mcast_port))
                socks.append(s)
            except Exception:
                pass

        def _extract_friendly_names(packet: bytes, target_list: list[str]):
            pos = 0
            while True:
                idx = packet.find(b"fn=", pos)
                if idx <= 0:
                    break
                length = packet[idx - 1]
                if 3 < length < 128 and idx + length <= len(packet):
                    fn = packet[idx + 3 : idx + length].decode("utf-8", errors="ignore").strip()
                    if fn and fn not in target_list:
                        target_list.append(fn)
                pos = idx + 3

        devices: list[str] = []
        end_time = time.time() + timeout

        while time.time() < end_time:
            for s in socks:
                while True:
                    try:
                        data, _ = s.recvfrom(4096)
                        _extract_friendly_names(data, devices)
                    except (BlockingIOError, socket.error):
                        break
            if devices:
                time.sleep(0.08)
                for s in socks:
                    while True:
                        try:
                            data, _ = s.recvfrom(4096)
                            _extract_friendly_names(data, devices)
                        except (BlockingIOError, socket.error):
                            break
                break
            time.sleep(0.015)

        for s in socks:
            try:
                s.close()
            except Exception:
                pass

        CastService._cached_cast_devices = list(devices)
        log.info(f"Varredura rápida mDNS concluída em {time.time() - t0:.2f}s: {devices}")
        return devices

    @staticmethod
    def setup_cdp_cast_mirroring(cdp_client, target_cast: str):
        """
        Configura os ouvintes do CDP para o domínio Cast e inicia a descoberta/espelhamento
        assim que a TV alvo for reportada pelo Chromium.
        """
        discovered_sinks: list[str] = []
        cast_state = {"started": False}

        if not target_cast:
            return discovered_sinks, cast_state

        def _on_sinks_updated(event):
            for sink in event.get("sinks", []):
                name = sink.get("name", "").strip()
                if name and name not in discovered_sinks:
                    discovered_sinks.append(name)
                    log.info(f"Dispositivo Cast detectado na rede: '{name}'")

                if name and name.lower() == target_cast.lower() and not cast_state["started"]:
                    cast_state["started"] = True
                    try:
                        log.info(f"Disparando Cast.startDesktopMirroring imediato para '{name}'...")
                        cdp_client.send("Cast.startDesktopMirroring", {"sinkName": name})
                        log.info(f"Transmissão de tela (Desktop Mirroring) iniciada com sucesso para '{name}'!")
                    except Exception as cast_err:
                        cast_state["started"] = False
                        log.error(f"Falha ao iniciar Cast.startDesktopMirroring imediato para '{name}': {cast_err}")

        def _on_issue_updated(event):
            issue = event.get("issueMessage")
            if issue:
                log.warning(f"Aviso do domínio Cast (CDP): {issue}")

        cdp_client.on("Cast.sinksUpdated", _on_sinks_updated)
        cdp_client.on("Cast.issueUpdated", _on_issue_updated)
        cdp_client.send("Cast.enable")
        log.info("Domínio CDP Cast habilitado. Acelerando descoberta mDNS em segundo plano...")

        threading.Thread(
            target=CastService.relay_mdns_for_chrome,
            kwargs={"duration_sec": 3.0},
            daemon=True
        ).start()

        return discovered_sinks, cast_state

    @staticmethod
    def ensure_desktop_cast(cdp_client, target_cast: str, discovered_sinks: list[str], cast_state: dict, timeout_sec: float = 4.0):
        """
        Garante que o espelhamento de tela seja iniciado caso o callback não tenha disparado a tempo.
        """
        if not target_cast or cast_state["started"]:
            return

        log.info(f"Aguardando resposta mDNS final da TV '{target_cast}'...")
        deadline = time.time() + timeout_sec
        while time.time() < deadline:
            for s in discovered_sinks:
                if s.lower() == target_cast.lower() and not cast_state["started"]:
                    cast_state["started"] = True
                    try:
                        cdp_client.send("Cast.startDesktopMirroring", {"sinkName": s})
                        log.info(f"Cast iniciado após espera mDNS para '{s}'!")
                        return
                    except Exception as e:
                        log.error(f"Erro ao forçar Cast para '{s}': {e}")
            time.sleep(0.1)

        # Última tentativa direta pelo nome literal
        if not cast_state["started"]:
            log.info(f"Tentativa forçada direta de Cast para '{target_cast}'...")
            try:
                cdp_client.send("Cast.startDesktopMirroring", {"sinkName": target_cast})
                cast_state["started"] = True
                log.info(f"Cast forçado direto aceito pelo Chrome para '{target_cast}'!")
            except Exception as final_cast_err:
                log.warning(f"Dispositivo Cast '{target_cast}' não respondeu a tempo: {final_cast_err}")
