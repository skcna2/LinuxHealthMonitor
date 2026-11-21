import paramiko
import os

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

