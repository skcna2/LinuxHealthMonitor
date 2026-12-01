import paramiko  # Librería externa que implementa el protocolo SSHv2 en Python (el "motor" de conexión)
import os        # Librería estándar para interactuar con el sistema operativo (comprobar archivos y rutas)
import socket    # Librería estándar de red necesaria para capturar errores de tiempo agotado (socket.timeout)


class GestorSSH:
    """ Clase encargada de gestionar la conexion ssh con el servidor remoto. 
    Aplica el principio de encapsulación: coulta la complejidad de Paramiko"""

    # 1. CONSTRUCTOR: Se ejecuta al crear el objeto en main.py (todavía NO abre la conexión de red)
    def __init__(self, host:str, usuario: str, ruta_clave: str, puerto :int = 22):
        # guardamos e estado de la conexion en el objeto self
        self.host= host
        self.usuario = usuario
        # Expande el '~' una sola vez al guardar el atributo (ej. "~/.ssh/id_rsa" -> "/home/pelu/.ssh/id_rsa")
        self.ruta_clave = os.path.expanduser(ruta_clave)
        self.puerto = puerto
        # Aquí se guardará el objeto real de Paramiko cuando nos conectemos (empieza en None porque aún no hay sesión)
        self.cliente : paramiko.SSHClient | None = None 

    # 2. MÉTODO DE CONEXIÓN: Abre el túnel SSH y guarda la sesión activa en self.cliente
    def conectar(self) -> tuple[bool,str]:
        """
        Establece la conexión SSH usando la clave privada.
        Devuelve una tupla: (True/False, mensaje_explicativo).
        """
        #Comprobamos que el archivo de la clave existe antes de conectar
        try:
            # Validación preventiva: si la ruta del JSON está mal, fallamos rápido con un mensaje claro
            if not os.path.exists(self.ruta_clave):
                return False, f"No se encuentra la clave privada en: {self.ruta_clave}"
            
            # 2. Inicializamos el cliente SSH de Paramiko
            self.cliente = paramiko.SSHClient()
            # 3. Política de hosts: Añade automáticamente la huella del servidor si es la primera vez que conectamos
            self.cliente.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            # 4. Nos conectamos usando key_filename (autenticación por clave pública/privada, más segura que contraseña)
            self.cliente.connect ( 
                hostname=self.host,
                username=self.usuario,
                port=self.puerto,
                key_filename=self.ruta_clave,
                timeout=10  # Si el servidor está apagado o la IP no responde, espera máximo 10 segundos y aborta
            )
            return True, "Conexion establecida correctamente."

        # Capturamos errores específicos para dar diagnósticos útiles a la interfaz gráfica sin cerrar la app
        except paramiko.AuthenticationException:
            return False, "Error de autenticación: Revisa que la clave privada corresponda al servidor."
        except paramiko.SSHException as e:
            return False, f"Error del protocolo SSH: {str(e)}"
        except Exception as e:
            return False, f"Error inesperado al conectar: {str(e)}"

    # 3. MÉTODO DE DESCONEXIÓN: Cierra el túnel de forma segura al salir de la aplicación
    def desconectar(self):
        # Solo intentamos cerrar si realmente había una conexión abierta
        if self.cliente:
            try:
                self.cliente.close()  # Cierra el socket SSH en el servidor remoto
                print("Se ha desconectado con éxito")
            except Exception as e:
                print(f"Aviso: error al cerrar la conexión SSH: {e}")
            finally:
                # El bloque 'finally' se ejecuta SIEMPRE (haya error o no), garantizando que el cliente vuelva a None
                self.cliente = None

    # 4. EJECUCIÓN DE COMANDOS: Envía una orden Bash al servidor y recoge su resultado
    def ejecutar_comando(self, comando:str, timeout: int = 10)-> tuple[bool, str, str]:
        """
        Ejecuta un comando en el servidor Linux remoto de forma síncrona.
        
        Parámetros:
            comando (str): Comando Bash a ejecutar (ej. 'whoami', 'free -m').
            timeout (int): Tiempo máximo de espera en segundos.
            
        Retorna:
            tuple[bool, str, str]: 
- exito (bool): True si el comando devolvió código de salida 0, False en caso contrario.
- salida (str): Salida estándar (stdout) limpia.
- error (str): Salida de error (stderr) o mensaje de excepción.
        """
        # 1. Comprobamos que haya una conexión activa antes de intentar nada
        if not self.cliente:
            return False, "", "No hay una conexión SSH activa con el servidor."

        try:
        # 2. Ejecutamos el comando en el canal SSH (devuelve los 3 canales estándar de Linux: entrada, salida y error)
            stdin, stdout, stderr =  self.cliente.exec_command(comando, timeout=timeout)        
        
        # 3. Leemos los streams (vienen en bytes), los decodificamos a texto UTF-8 y quitamos saltos de línea finales
            salida = stdout.read().decode("utf-8").strip()
            error = stderr.read().decode("utf-8").strip()

        # 4. Obtenemos el código de salida del comando en Linux (en Unix/Linux, 0 significa éxito; >0 significa fallo)
            codigo_salida = stdout.channel.recv_exit_status()

            if codigo_salida == 0:
                return True, salida, error
            else:
                # Si el comando falló (ej. archivo no encontrado), devolvemos False y el motivo del error
                mensaje_error =  error if error else f"El comando finalizó con código de error {codigo_salida}"    
                return False,salida, mensaje_error
            
        # Controlamos que un comando colgado o una caída de red no bloqueen ni cierren la aplicación
        except (TimeoutError, socket.timeout):
            return False, "", f"Tiempo de espera agotado ({timeout}s) al ejecutar: {comando}"
        except paramiko.SSHException as e:
            return False, "", f"Error de comunicación SSH: {str(e)}"
        except Exception as e:
            return False, "", f"Error inesperado al ejecutar el comando: {str(e)}"