from dataclasses import dataclass, field, asdict  # Herramientas para crear clases de datos limpias y pasarlas a diccionario
import re  # Librería de expresiones regulares para extraer datos de textos desestructurados
from typing import Any  # Tipo genérico para anotaciones de tipado (type hints)


# @dataclass genera automáticamente __init__, __repr__, etc. Sirve como molde tipado para los datos del servidor
@dataclass
class MetricasSistema:
    """Estructura tipada que encapsula el estado y métricas del servidor remoto."""
    exito: bool = True  # Indica si la recolección global funcionó (pasa a False si fallan las 3 métricas)
    cpu_porcentaje: float = 0.0
    cpu_estado: str = "DESCONOCIDO"
    ram_total_mb: int = 0
    ram_usada_mb: int = 0
    ram_porcentaje: float = 0.0
    ram_estado: str = "DESCONOCIDO"
    # field(default_factory=list) crea una lista nueva vacía para cada objeto (evita compartir listas entre instancias)
    interfaces_red: list[dict[str, str]] = field(default_factory=list)
    errores: list[str] = field(default_factory=list)

    def a_diccionario(self) -> dict[str, Any]:
        """Serializa el objeto a un diccionario estándar listo para la UI o JSON."""
        # asdict() convierte recursivamente la dataclass y sus listas internas en un dict normal de Python
        return asdict(self)


# Función auxiliar privada (empieza por '_') que traduce un porcentaje a una etiqueta de gravedad
def _evaluar_umbral(valor: float, aviso: float = 70.0, critico: float = 85.0) -> str:
    """Clasifica una métrica porcentual según umbrales de salud del sistema."""
    if valor >= critico:
        return "CRITICO"
    if valor >= aviso:
        return "ADVERTENCIA"
    return "NORMAL"


# Función auxiliar privada que suma los contadores de tiempo del procesador de una línea de /proc/stat
def _extraer_tiempos_cpu(linea_proc_stat: str) -> tuple[int, int]:
    """
    Extrae (tiempo_total, tiempo_inactivo) de una línea 'cpu ...' de /proc/stat.Solo la primera linea, el resto son los hilos CPU
    Columnas: user, nice, system, idle, iowait, irq, softirq, steal...
    """
    # Validamos que la línea corresponda al resumen global de CPU ('cpu ') y no a un núcleo concreto ('cpu0')
    if not linea_proc_stat.startswith("cpu "):
        raise ValueError(f"Formato inesperado en /proc/stat: {linea_proc_stat}")

    # .split()[1:] separa por espacios e ignora la palabra 'cpu'. La list comprehension convierte cada número a entero
    tiempos = [int(valor) for valor in linea_proc_stat.split()[1:]]
    # El tiempo total transcurrido es la suma de todos los estados del kernel
    tiempo_total = sum(tiempos)
    # El tiempo que la CPU estuvo sin hacer nada es 'idle' (posición 3) + 'iowait' (posición 4, espera de disco)
    tiempo_inactivo = tiempos[3] + (tiempos[4] if len(tiempos) > 4 else 0)

    return tiempo_total, tiempo_inactivo


# Calcula el porcentaje real de CPU restando dos fotos tomadas con 0.5 segundos de diferencia
def _calcular_cpu_diferencial(salida_dos_lecturas: str) -> float:
    """
    Calcula el uso instantáneo de CPU (%) comparando dos muestras de /proc/stat
    separadas en el tiempo mediante la diferencia (delta) de ticks del kernel.
    """
    # Filtra el texto recibido quedándose solo con las líneas limpias que empiezan por 'cpu '
    lineas = [
        linea.strip()
        for linea in salida_dos_lecturas.splitlines()
        if linea.strip().startswith("cpu ")
    ]

    # Si no llegaron las 2 muestras esperadas, lanzamos un error controlado
    if len(lineas) < 2:
        raise ValueError("Se requieren dos muestras de /proc/stat para calcular el delta de CPU.")

    # Extraemos los tiempos acumulados en el instante 1 y en el instante 2 (0.5s después)
    total_1, inactivo_1 = _extraer_tiempos_cpu(lineas[0])
    total_2, inactivo_2 = _extraer_tiempos_cpu(lineas[1])

    # Calculamos cuánto tiempo ha pasado entre ambas muestras (delta)
    delta_total = total_2 - total_1
    delta_inactivo = inactivo_2 - inactivo_1

    # Evitamos división por cero si por algún motivo el reloj no avanzó
    if delta_total <= 0:
        return 0.0

    # El tiempo activo es (delta_total - delta_inactivo). Dividido entre el total y multiplicado por 100 da el %
    uso = ((delta_total - delta_inactivo) / delta_total) * 100
    return round(uso, 1)  # Redondeamos a 1 decimal (ej. 14.3)


# Extrae los datos de memoria RAM leyendo el fichero virtual /proc/meminfo del kernel Linux
def _parsear_ram_desde_proc(salida_meminfo: str) -> tuple[int, int, float]:
    """
    Extrae MemTotal y MemAvailable de /proc/meminfo usando expresiones regulares (re)
    y calcula la memoria usada en MB y su porcentaje.
    """
    # Busca líneas que empiecen por MemTotal: o MemAvailable: seguidas de espacios y captura el número antes de 'kB'
    patron = re.compile(r"^(MemTotal|MemAvailable):\s+(\d+)\s+kB", re.MULTILINE)
    # patron.findall() devuelve [('MemTotal', '4014080'), ('MemAvailable', '2980120')] y lo pasamos a diccionario
    valores_kb = {clave: int(valor) for clave, valor in patron.findall(salida_meminfo)}

    # Comprobamos que ambos datos se encontraron correctamente
    if "MemTotal" not in valores_kb or "MemAvailable" not in valores_kb:
        raise ValueError("No se encontraron MemTotal o MemAvailable en /proc/meminfo")

    # Convertimos de kilobytes (kB) a megabytes (MB) usando división entera (// 1024)
    total_mb = valores_kb["MemTotal"] // 1024
    disponible_mb = valores_kb["MemAvailable"] // 1024
    # La memoria realmente ocupada es la total menos la disponible para nuevas aplicaciones
    usada_mb = total_mb - disponible_mb
    porcentaje = round((usada_mb / total_mb) * 100, 1) if total_mb > 0 else 0.0

    return total_mb, usada_mb, porcentaje


# Extrae el nombre de cada tarjeta de red activa y su dirección IPv4
def _parsear_interfaces_red(salida_ip: str) -> list[dict[str, str]]:
    """
    Parsea la salida de 'ip -4 -o addr show' mediante regex con grupos nombrados
    para obtener interfaz e IP en formato CIDR.
    """
    # Grupos nombrados (?P<nombre>...): captura el nombre de la interfaz (\S+) y la IP con su máscara (\d+...\d+/\d+)
    patron = re.compile(r"^\d+:\s+(?P<interfaz>\S+)\s+inet\s+(?P<ip>\d+\.\d+\.\d+\.\d+/\d+)")
    interfaces = []

    for linea in salida_ip.splitlines():
        coincidencia = patron.search(linea.strip())
        if coincidencia:
            # groupdict() crea directamente el diccionario {'interfaz': 'eth0', 'ip': '192.168.1.50/24'}
            datos = coincidencia.groupdict()
            # Descartamos la interfaz virtual interna 'lo' (localhost 127.0.0.1)
            if datos["interfaz"] != "lo":
                interfaces.append(datos)

    return interfaces


# FUNCIÓN PÚBLICA PRINCIPAL: Es la única que llaman la UI o main.py desde fuera de este módulo
def obtener_metricas_basicas(gestor_ssh) -> dict[str, Any]:
    """
    Orquesta la recolección de métricas del servidor remoto delegando el parseo
    y la lógica de negocio a funciones puras en Python.
    """
    # Creamos una instancia vacía de nuestra dataclass con valores iniciales seguros
    metricas = MetricasSistema()

    # 1. Dos lecturas de /proc/stat separadas por 0.5s en una sola llamada SSH
    comando_cpu = "head -n 1 /proc/stat && sleep 0.5 && head -n 1 /proc/stat"
    ok_cpu, out_cpu, err_cpu = gestor_ssh.ejecutar_comando(comando_cpu)
    if ok_cpu and out_cpu:
        try:
            metricas.cpu_porcentaje = _calcular_cpu_diferencial(out_cpu)
            metricas.cpu_estado = _evaluar_umbral(metricas.cpu_porcentaje)
        except (ValueError, IndexError) as e:
            # Si el texto vino corrupto, guardamos el fallo en la lista sin detener el resto de métricas
            metricas.errores.append(f"Error parseando CPU: {e}")
    else:
        metricas.errores.append(f"Fallo lectura CPU: {err_cpu}")

    # 2. Lectura directa del kernel para RAM (/proc/meminfo)
    # Con 'head -n 5' basta porque MemTotal y MemAvailable siempre están en las 3 primeras líneas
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

    # 3. Interfaces de red IPv4 ('-o' muestra cada interfaz en una sola línea fácil de parsear)
    ok_red, out_red, err_red = gestor_ssh.ejecutar_comando("ip -4 -o addr show")
    if ok_red and out_red:
        metricas.interfaces_red = _parsear_interfaces_red(out_red)
    else:
        metricas.errores.append(f"Fallo lectura Red: {err_red}")

    # Si las 3 consultas independientes fallaron, marcamos el resultado global como fallido (exito = False)
    if len(metricas.errores) == 3:
        metricas.exito = False

    # Devolvemos el diccionario listo para que VentanaPrincipal lo pinte en pantalla
    return metricas.a_diccionario()