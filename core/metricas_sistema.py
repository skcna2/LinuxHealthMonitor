from dataclasses import dataclass, field, asdict
import re
from typing import Any


@dataclass
class MetricasSistema:
    """Estructura tipada que encapsula el estado y métricas del servidor remoto."""
    exito: bool = True
    cpu_porcentaje: float = 0.0
    cpu_estado: str = "DESCONOCIDO"
    ram_total_mb: int = 0
    ram_usada_mb: int = 0
    ram_porcentaje: float = 0.0
    ram_estado: str = "DESCONOCIDO"
    interfaces_red: list[dict[str, str]] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)

    def a_diccionario(self) -> dict[str, Any]:
        """Serializa el objeto a un diccionario estándar listo para la UI o JSON."""
        return asdict(self)


def _evaluar_umbral(valor: float, aviso: float = 70.0, critico: float = 85.0) -> str:
    """Clasifica una métrica porcentual según umbrales de salud del sistema."""
    if valor >= critico:
        return "CRITICO"
    if valor >= aviso:
        return "ADVERTENCIA"
    return "NORMAL"


def _extraer_tiempos_cpu(linea_proc_stat: str) -> tuple[int, int]:
    """
    Extrae (tiempo_total, tiempo_inactivo) de una línea 'cpu ...' de /proc/stat.Solo la primera linea, el resto son los hilos CPU
    Columnas: user, nice, system, idle, iowait, irq, softirq, steal...
    """
    if not linea_proc_stat.startswith("cpu "):
        raise ValueError(f"Formato inesperado en /proc/stat: {linea_proc_stat}")

    tiempos = [int(valor) for valor in linea_proc_stat.split()[1:]]
    tiempo_total = sum(tiempos)
    # idle (índice 3) + iowait (índice 4 si existe)
    tiempo_inactivo = tiempos[3] + (tiempos[4] if len(tiempos) > 4 else 0)

    return tiempo_total, tiempo_inactivo


def _calcular_cpu_diferencial(salida_dos_lecturas: str) -> float:
    """
    Calcula el uso instantáneo de CPU (%) comparando dos muestras de /proc/stat
    separadas en el tiempo mediante la diferencia (delta) de ticks del kernel.
    """
    lineas = [
        linea.strip()
        for linea in salida_dos_lecturas.splitlines()
        if linea.strip().startswith("cpu ")
    ]

    if len(lineas) < 2:
        raise ValueError("Se requieren dos muestras de /proc/stat para calcular el delta de CPU.")

    total_1, inactivo_1 = _extraer_tiempos_cpu(lineas[0])
    total_2, inactivo_2 = _extraer_tiempos_cpu(lineas[1])

    delta_total = total_2 - total_1
    delta_inactivo = inactivo_2 - inactivo_1

    if delta_total <= 0:
        return 0.0

    uso = ((delta_total - delta_inactivo) / delta_total) * 100
    return round(uso, 1)


def _parsear_ram_desde_proc(salida_meminfo: str) -> tuple[int, int, float]:
    """
    Extrae MemTotal y MemAvailable de /proc/meminfo usando expresiones regulares (re)
    y calcula la memoria usada en MB y su porcentaje.
    """
    patron = re.compile(r"^(MemTotal|MemAvailable):\s+(\d+)\s+kB", re.MULTILINE)
    valores_kb = {clave: int(valor) for clave, valor in patron.findall(salida_meminfo)}

    if "MemTotal" not in valores_kb or "MemAvailable" not in valores_kb:
        raise ValueError("No se encontraron MemTotal o MemAvailable en /proc/meminfo")

    total_mb = valores_kb["MemTotal"] // 1024
    disponible_mb = valores_kb["MemAvailable"] // 1024
    usada_mb = total_mb - disponible_mb
    porcentaje = round((usada_mb / total_mb) * 100, 1) if total_mb > 0 else 0.0

    return total_mb, usada_mb, porcentaje


def _parsear_interfaces_red(salida_ip: str) -> list[dict[str, str]]:
    """
    Parsea la salida de 'ip -4 -o addr show' mediante regex con grupos nombrados
    para obtener interfaz e IP en formato CIDR.
    """
    patron = re.compile(r"^\d+:\s+(?P<interfaz>\S+)\s+inet\s+(?P<ip>\d+\.\d+\.\d+\.\d+/\d+)")
    interfaces = []

    for linea in salida_ip.splitlines():
        coincidencia = patron.search(linea.strip())
        if coincidencia:
            datos = coincidencia.groupdict()
            if datos["interfaz"] != "lo":
                interfaces.append(datos)

    return interfaces


def obtener_metricas_basicas(gestor_ssh) -> dict[str, Any]:
    """
    Orquesta la recolección de métricas del servidor remoto delegando el parseo
    y la lógica de negocio a funciones puras en Python.
    """
    metricas = MetricasSistema()

    # 1. Dos lecturas de /proc/stat separadas por 0.5s en una sola llamada SSH
    comando_cpu = "head -n 1 /proc/stat && sleep 0.5 && head -n 1 /proc/stat"
    ok_cpu, out_cpu, err_cpu = gestor_ssh.ejecutar_comando(comando_cpu)
    if ok_cpu and out_cpu:
        try:
            metricas.cpu_porcentaje = _calcular_cpu_diferencial(out_cpu)
            metricas.cpu_estado = _evaluar_umbral(metricas.cpu_porcentaje)
        except (ValueError, IndexError) as e:
            metricas.errores.append(f"Error parseando CPU: {e}")
    else:
        metricas.errores.append(f"Fallo lectura CPU: {err_cpu}")

    # 2. Lectura directa del kernel para RAM (/proc/meminfo)
    ok_ram, out_ram, err_ram = gestor_ssh.ejecutar_comando("head -n 5 /proc/meminfo")
    if ok_ram and out_ram:
        try:
            total, usada, pct = _parsear_ram_desde_proc(out_ram)
            metricas.ram_total_mb = total
            metricas.ram_usada_mb = usada
            metricas.ram_porcentaje = pct
            metricas.ram_estado = _evaluar_umbral(pct)
        except ValueError as e:
            metricas.errores.append(f"Error parseando RAM: {e}")
    else:
        metricas.errores.append(f"Fallo lectura RAM: {err_ram}")

    # 3. Interfaces de red IPv4
    ok_red, out_red, err_red = gestor_ssh.ejecutar_comando("ip -4 -o addr show")
    if ok_red and out_red:
        metricas.interfaces_red = _parsear_interfaces_red(out_red)
    else:
        metricas.errores.append(f"Fallo lectura Red: {err_red}")

    if len(metricas.errores) == 3:
        metricas.exito = False

    return metricas.a_diccionario()