import json
from core.gestor_ssh import GestorSSH
from ui.ventana_principal import VentanaPrincipal


def crear_gestor():
    # 1. Leemos el archivo de configuracion
    try:
        with open("config.json", "r", encoding="utf-8") as archivo:
            config = json.load(archivo)
    except FileNotFoundError:
        print("Error: No se encuentra el fichero JSON")
        return None
    except json.JSONDecodeError:
        print("Error: No se pudo descodificar el fichero")
        return None

    # 2. Extraemos los datos del servidor
    datos_servidor = config.get("servidor", {})
    host = datos_servidor.get("host")
    usuario = datos_servidor.get("usuario")
    puerto = datos_servidor.get("puerto", 22)
    ruta_clave = datos_servidor.get("ruta_clave")

    # 3. Comprobamos que están todos los campos necesarios
    if not all([host, usuario, ruta_clave]):
        print("No disponemos de los campos necesarios para la conexion")
        return None

    # 4. Devolvemos la instancia lista para conectar desde la UI
    return GestorSSH(host=host, usuario=usuario, ruta_clave=ruta_clave, puerto=puerto)


if __name__ == "__main__":
    gestor = crear_gestor()

    if gestor:
        app = VentanaPrincipal(gestor_ssh=gestor)
        app.mainloop()