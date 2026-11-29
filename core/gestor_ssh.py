import paramiko
import os
import socket


class GestorSSH:

    """ Clase encargada de gestionar la conexion ssh con el servidor remoto. 
    Aplica el principio de encapsulación: coulta la complejidad de Paramiko"""

    def __init__(self, host:str, usuario: str, ruta_clave: str, puerto :int = 22):
        # guardamos e estado de la conexion en el objeto self
        self.host= host
        self.usuario = usuario
        # Expande el '~' una sola vez al guardar el atributo
        self.ruta_clave = os.path.expanduser(ruta_clave)
        self.puerto = puerto
        # Aquí se guardará el objeto real de Paramiko
        self.cliente : paramiko.SSHClient | None = None 

    def conectar(self) -> tuple[bool,str]:
        
        """
        Establece la conexión SSH usando la clave privada.
        Devuelve una tupla: (True/False, mensaje_explicativo).
        """
        #Comprobamos que el archivo de la clave existe antes de conectar

        try:
            if not os.path.exists(self.ruta_clave):
                return False, f"No se encuentra la clave privada en: {self.ruta_clave}"
            
            # 2. Inicializamos el cliente SSH
            self.cliente = paramiko.SSHClient()
            # 3. Política de hosts: Añade automáticamente el host si no se conoce
            self.cliente.set_missing_host_key_policy(paramiko.AutoAddPolicy())

            # 4. Nos conectamos usando key_filename

            self.cliente.connect ( 

                hostname=self.host,
                username=self.usuario,
                port=self.puerto,
                key_filename=self.ruta_clave,
                timeout=10
            )
            return True, "Conexion establecida correctamente."

        except paramiko.AuthenticationException:
            return False, "Error de autenticación: Revisa que la clave privada corresponda al servidor."
        except paramiko.SSHException as e:
            return False, f"Error del protocolo SSH: {str(e)}"
        except Exception as e:
            return False, f"Error inesperado al conectar: {str(e)}"

    def desconectar(self):
        if self.cliente:
            try:
                self.cliente.close()
                print("Se ha desconectado con éxito")
            except Exception as e:
                print(f"Aviso: error al cerrar la conexión SSH: {e}")
            finally:
                self.cliente = None

    #Funcion para ejecutar comandos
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
        # 2. Ejecutamos el comando en el canal SSH
            stdin, stdout, stderr =  self.cliente.exec_command(comando, timeout=timeout)        
        
        # 3. Leemos los streams y decodificamos a UTF-8 eliminando espacios/saltos sobrantes
            salida = stdout.read().decode("utf-8").strip()
            error = stderr.read().decode("utf-8").strip()

        # 4. Obtenemos el código de salida del comando en Linux (0 = éxito)
            codigo_salida = stdout.channel.recv_exit_status()

            if codigo_salida == 0:
                return True, salida, error
            else:
                mensaje_error =  error if error else f"El comando finalizó con código de error {codigo_salida}"    
                return False,salida, mensaje_error
            
        except (TimeoutError, socket.timeout):
            return False, "", f"Tiempo de espera agotado ({timeout}s) al ejecutar: {comando}"
        except paramiko.SSHException as e:
            return False, "", f"Error de comunicación SSH: {str(e)}"
        except Exception as e:
            return False, "", f"Error inesperado al ejecutar el comando: {str(e)}"
