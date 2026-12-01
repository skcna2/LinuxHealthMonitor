import json  # Librería estándar de Python para leer y transformar archivos en formato JSON
from core.gestor_ssh import GestorSSH  # Importamos nuestra clase encargada de la conexión SSH
from ui.ventana_principal import VentanaPrincipal  # Importamos nuestra ventana gráfica principal


# Función que lee la configuración y fabrica el objeto GestorSSH.
# La anotación '-> GestorSSH | None' indica que devuelve un objeto GestorSSH si todo va bien, o None si hay algún error.
def crear_gestor()-> GestorSSH | None:
    # 1. Leemos el archivo de configuracion
    try:
        # 'with open(...)' abre el archivo de forma segura y garantiza que se cierre automáticamente al terminar el bloque
        with open("config.json", "r", encoding="utf-8") as archivo:
            # json.load() transforma el texto del archivo JSON en un diccionario de Python
            config = json.load(archivo)
    except FileNotFoundError:
        # Si el archivo config.json no existe en la carpeta, capturamos el fallo sin que el programa explote
        print("Error: No se encuentra el fichero JSON")
        return None
    except json.JSONDecodeError:
        # Si el archivo existe pero tiene una coma mal puesta o sintaxis inválida, capturamos el error de lectura
        print("Error: No se pudo descodificar el fichero")
        return None

    # 2. Extraemos los datos del servidor
    # Busca la sección "servidor" dentro del diccionario. Si no existe, devuelve {} (vacío) para evitar errores
    datos_servidor = config.get("servidor", {})
    # Extrae cada campo de forma segura (.get() devuelve None si falta la clave, en lugar de lanzar KeyError)
    host = datos_servidor.get("host")
    usuario = datos_servidor.get("usuario")
    puerto = datos_servidor.get("puerto", 22)  # Si no se indica puerto en el JSON, usa el puerto SSH estándar (22)
    ruta_clave = datos_servidor.get("ruta_clave")

    # 3. Comprobamos que están todos los campos necesarios
    # all([...]) devuelve True solo si los tres datos obligatorios tienen contenido (ni None ni vacío "")
    if not all([host, usuario, ruta_clave]):
        print("No disponemos de los campos necesarios para la conexion")
        return None  # Corta la ejecución y avisa de que no se puede crear el gestor

    # 4. Devolvemos la instancia lista para conectar desde la UI
    # Crea el objeto GestorSSH con las credenciales cargadas (aún sin abrir la red) y lo devuelve
    return GestorSSH(host=host, usuario=usuario, ruta_clave=ruta_clave, puerto=puerto)


# Punto de entrada estándar en Python: este bloque solo se ejecuta si lanzas directamente 'python main.py'
if __name__ == "__main__":
    # Llamamos a crear_gestor() para leer el JSON y obtener nuestro objeto GestorSSH preparado
    gestor = crear_gestor()

    # Si crear_gestor() devolvió un objeto válido (es decir, no devolvió None por algún error):
    if gestor:
        # Inyectamos el objeto 'gestor' dentro de la ventana gráfica (Inyección de Dependencias)
        app = VentanaPrincipal(gestor_ssh=gestor)
        # Inicia el bucle infinito de eventos de la interfaz: dibuja la ventana y la mantiene abierta escuchando clics
        app.mainloop()