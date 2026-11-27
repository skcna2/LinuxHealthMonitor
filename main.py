import json
from core.gestor_ssh import GestorSSH

def probarconexion():

    print("Iniciando prueba de conexion desde main.py")

    # 1. Leemos el archivo de configuracion

    try:
        with open("config.json","r") as archivo:
            config = json.load(archivo)
    
    except FileNotFoundError:
        print("Error: No se encuentra el fichero JSON")
        return
    except json.JSONDecodeError:
        print("Error: No se pudo descodificar el fichero")
        return

    # 2. Extraemos los datos del servidor

    datos_servidor = config.get("servidor",{})
    host = datos_servidor.get("host")
    usuario = datos_servidor.get("usuario")
    puerto = datos_servidor.get("puerto",22)
    ruta_clave = datos_servidor.get("ruta_clave")

    #Comprobamos que están todos los campos necesarios

    if not all([host,usuario,ruta_clave]):
        print("no disponemos de los campos necesarios para la conexion")
        return

    print(f"Conectando a {host} como usuario {usuario}")

    # 4. Instanciamos la clase GestorSSH para llamar al metodo conectar
    
    gestor = GestorSSH(host= host, usuario=usuario, ruta_clave=ruta_clave, puerto=puerto)

    # Llamamos al metodo para conectar

    exito, mensaje = gestor.conectar()

    print(f"Hemos conectado con {exito}, {mensaje}")

    return gestor

def probardesconexion(gestor):
    if gestor:
        gestor.desconectar()


gestor = probarconexion()

if gestor:
    exito, salida, error = gestor.ejecutar_comando("uname -a")
    print(f"Éxito: {exito} | Salida: {salida} | Error: {error}")

probardesconexion(gestor)



    