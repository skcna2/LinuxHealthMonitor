import threading  # Permite ejecutar tareas en segundo plano (hilos) para que la ventana no se congele
import customtkinter as ctk  # Librería gráfica moderna basada en Tkinter

# Importamos nuestras propias piezas del backend (carpeta core)
from core.gestor_ssh import GestorSSH
from core.metricas_sistema import obtener_metricas_basicas

# Configuración global de aspecto para toda la aplicación
ctk.set_appearance_mode("dark")  # Fuerza el modo oscuro
ctk.set_default_color_theme("blue")  # Color azul para botones y barras de progreso


# Definimos nuestra ventana principal heredando de ctk.CTk (la ventana raíz de CustomTkinter)
class VentanaPrincipal(ctk.CTk):

    # 1. CONSTRUCTOR: Se ejecuta UNA SOLA VEZ al crear la ventana en main.py
    def __init__(self, gestor_ssh: GestorSSH):
        super().__init__()  # Inicializa la ventana base de CustomTkinter (obligatorio)

        # Guardamos el objeto GestorSSH que nos pasó main.py (Inyección de Dependencias)
        self.gestor_ssh = gestor_ssh

        # Propiedades básicas t generales de la ventana del sistema operativo
        self.title(f"Linux Health Monitor - {self.gestor_ssh.host}")  # Título superior
        self.geometry("760x520")  # Tamaño inicial: 760px de ancho x 520px de alto
        self.minsize(680, 480)  # Tamaño mínimo al que el usuario puede encoger la ventana

        # Llamamos a nuestra función interna que dibuja todos los cuadros, textos y botones
        self._construir_interfaz()

        # Interceptamos el clic en la "X" de cerrar ventana para desconectar el SSH antes de salir
        self.protocol("WM_DELETE_WINDOW", self._al_cerrar)

    # 2. DISEÑO VISUAL: Crea y coloca todos los widgets en pantalla (se llama desde __init__)
    def _construir_interfaz(self) -> None:
        # Configuramos la ventana como una cuadrícula (grid) de 2 columnas iguales (0 y 1)
        self.grid_columnconfigure((0, 1), weight=1)
        # Hacemos que la fila 2 (la caja de red de abajo) crezca verticalmente si agrandas la ventana
        self.grid_rowconfigure(2, weight=1)

        # --- BLOQUE A: CABECERA SUPERIOR ---
        # CTkFrame es una caja/contenedor gris oscuro donde agrupar elementos
        frame_superior = ctk.CTkFrame(self)
        # Lo colocamos en fila 0, ocupando 2 columnas (columnspan=2), estirado de izquierda a derecha (sticky="ew")
        frame_superior.grid(row=0, column=0, columnspan=2, padx=20, pady=(20, 10), sticky="ew")
        frame_superior.grid_columnconfigure(0, weight=1)  # Empuja el botón hacia la derecha

        # Título grande dentro de la cabecera (no lleva 'self.' porque nunca va a cambiar de texto)
        ctk.CTkLabel(
            frame_superior,
            text="Linux Health Monitor",
            font=ctk.CTkFont(size=22, weight="bold")
        ).grid(row=0, column=0, padx=15, pady=(12, 2), sticky="w")

        # Etiqueta de estado (SÍ lleva 'self.' porque luego la cambiaremos a verde o rojo)
        self.lbl_estado_conexion = ctk.CTkLabel(
            frame_superior,
            text=f"Objetivo: {self.gestor_ssh.usuario}@{self.gestor_ssh.host} (Desconectado)",
            text_color="#A0A0A0",
            font=ctk.CTkFont(size=13)
        )
        self.lbl_estado_conexion.grid(row=1, column=0, padx=15, pady=(0, 12), sticky="w")

        # Botón principal. 'command=self._iniciar_actualizacion' conecta el clic con esa función
        self.btn_conectar = ctk.CTkButton(
            frame_superior,
            text="Conectar y Analizar",
            command=self._iniciar_actualizacion,
            width=160,
            height=38,
            font=ctk.CTkFont(size=14, weight="bold")
        )
        # rowspan=2 hace que el botón ocupe la altura de las dos etiquetas de la izquierda
        self.btn_conectar.grid(row=0, column=1, rowspan=2, padx=15, pady=12)

        # --- BLOQUE B: TARJETA CPU (Fila 1, Columna 0 - Izquierda) ---
        frame_cpu = ctk.CTkFrame(self)
        frame_cpu.grid(row=1, column=0, padx=(20, 10), pady=10, sticky="nsew")

        # Dentro de cada tarjeta usamos .pack() para apilar elementos centrados uno debajo de otro
        ctk.CTkLabel(
            frame_cpu, text="USO DE CPU", font=ctk.CTkFont(size=14, weight="bold"), text_color="#A0A0A0"
        ).pack(pady=(15, 5))

        self.lbl_cpu_valor = ctk.CTkLabel(frame_cpu, text="-- %", font=ctk.CTkFont(size=36, weight="bold"))
        self.lbl_cpu_valor.pack(pady=5)

        self.barra_cpu = ctk.CTkProgressBar(frame_cpu, width=220)
        self.barra_cpu.set(0)  # Las barras de CustomTkinter van de 0.0 (vacía) a 1.0 (llena)
        self.barra_cpu.pack(pady=8)

        self.lbl_cpu_estado = ctk.CTkLabel(frame_cpu, text="ESTADO: N/D", font=ctk.CTkFont(size=13, weight="bold"))
        self.lbl_cpu_estado.pack(pady=(5, 15))

        # --- BLOQUE C: TARJETA RAM (Fila 1, Columna 1 - Derecha) ---
        frame_ram = ctk.CTkFrame(self)
        frame_ram.grid(row=1, column=1, padx=(10, 20), pady=10, sticky="nsew")

        ctk.CTkLabel(
            frame_ram, text="MEMORIA RAM", font=ctk.CTkFont(size=14, weight="bold"), text_color="#A0A0A0"
        ).pack(pady=(15, 5))

        self.lbl_ram_valor = ctk.CTkLabel(frame_ram, text="-- %", font=ctk.CTkFont(size=36, weight="bold"))
        self.lbl_ram_valor.pack(pady=5)

        self.barra_ram = ctk.CTkProgressBar(frame_ram, width=220)
        self.barra_ram.set(0)
        self.barra_ram.pack(pady=8)

        self.lbl_ram_detalle = ctk.CTkLabel(frame_ram, text="0 MB / 0 MB (N/D)", font=ctk.CTkFont(size=13))
        self.lbl_ram_detalle.pack(pady=(5, 15))

        # --- BLOQUE D: TARJETA RED (Fila 2, ocupa ambas columnas) ---
        frame_red = ctk.CTkFrame(self)
        frame_red.grid(row=2, column=0, columnspan=2, padx=20, pady=(10, 20), sticky="nsew")
        frame_red.grid_columnconfigure(0, weight=1)
        frame_red.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            frame_red,
            text="INTERFACES DE RED ACTIVAS (IPv4)",
            font=ctk.CTkFont(size=14, weight="bold"),
            text_color="#A0A0A0"
        ).grid(row=0, column=0, padx=15, pady=(12, 5), sticky="w")

        # Caja de texto multilínea con fuente monoespaciada (Consolas) para alinear columnas
        self.caja_red = ctk.CTkTextbox(frame_red, font=ctk.CTkFont(family="Consolas", size=14))
        self.caja_red.grid(row=1, column=0, padx=15, pady=(0, 15), sticky="nsew")
        self.caja_red.insert("0.0", "Pulsa 'Conectar y Analizar' para obtener los datos del servidor...")
        self.caja_red.configure(state="disabled")  # Modo solo lectura para que el usuario no pueda borrar el texto

    # 3. FUNCIÓN AUXILIAR DE COLOR: Traduce texto de estado a código de color hexadecimal
    def _obtener_color_estado(self, estado: str) -> str:
        # Busca el estado en el diccionario; si no existe, devuelve gris (#A0A0A0)
        return {"NORMAL": "#2ECC71", "ADVERTENCIA": "#F39C12", "CRITICO": "#E74C3C"}.get(estado, "#A0A0A0")

    # 4. EVENTO DE CLIC: Se dispara al pulsar el botón "Conectar y Analizar"
    def _iniciar_actualizacion(self) -> None:
        # Bloqueamos el botón temporalmente para evitar que el usuario haga 10 clics seguidos
        self.btn_conectar.configure(state="disabled", text="Consultando...")
        self.lbl_estado_conexion.configure(text="Estado: Conectando por SSH...", text_color="#F39C12")

        # Lanzamos la red en un hilo secundario (daemon=True hace que muera si cierras la app)
        # Si lo hiciéramos aquí sin hilo, la ventana se quedaría congelada durante el SSH
        threading.Thread(target=self._tarea_obtener_datos, daemon=True).start()

    # 5. TRABAJO EN SEGUNDO PLANO: Corre en el hilo secundario (NO puede tocar widgets directamente)
    def _tarea_obtener_datos(self) -> None:
        # Si aún no estamos conectados por SSH, abrimos la conexión ahora
        if not self.gestor_ssh.cliente:
            ok, msg = self.gestor_ssh.conectar()
            if not ok:
                # self.after(0, ...) le pide al hilo principal de la ventana que ejecute _mostrar_error
                self.after(0, self._mostrar_error, msg)
                return

        # Pedimos las métricas al backend (esto tarda ~0.5s por el sleep del cálculo de CPU)
        metricas = obtener_metricas_basicas(self.gestor_ssh)

        # Cuando llegan los datos, se los pasamos al hilo principal para que los pinte en pantalla
        self.after(0, self._actualizar_vista, metricas)

    # 6. ACTUALIZACIÓN VISUAL: Recibe el diccionario de métricas y pinta los datos en la ventana
    def _actualizar_vista(self, metricas: dict) -> None:
        # Reactivamos el botón cambiando su texto
        self.btn_conectar.configure(state="normal", text="Refrescar Métricas")

        # Si el diccionario indica fallo global, mostramos el error y salimos
        if not metricas.get("exito"):
            self._mostrar_error(" | ".join(metricas.get("errores", ["Error desconocido"])))
            return

        # Marcamos la cabecera en verde como conectada
        self.lbl_estado_conexion.configure(text=f"Estado: Conectado a {self.gestor_ssh.host}", text_color="#2ECC71")

        # --- Pintar datos de CPU ---
        cpu_pct = metricas.get("cpu_porcentaje", 0.0)
        cpu_est = metricas.get("cpu_estado", "N/D")
        color_cpu = self._obtener_color_estado(cpu_est)

        self.lbl_cpu_valor.configure(text=f"{cpu_pct:.1f} %", text_color=color_cpu)
        self.barra_cpu.set(min(cpu_pct / 100.0, 1.0))  # Convertimos 0-100% a escala 0.0-1.0
        self.barra_cpu.configure(progress_color=color_cpu)
        self.lbl_cpu_estado.configure(text=f"ESTADO: {cpu_est}", text_color=color_cpu)

        # --- Pintar datos de RAM ---
        ram_pct = metricas.get("ram_porcentaje", 0.0)
        ram_usada = metricas.get("ram_usada_mb", 0)
        ram_total = metricas.get("ram_total_mb", 0)
        ram_est = metricas.get("ram_estado", "N/D")
        color_ram = self._obtener_color_estado(ram_est)

        self.lbl_ram_valor.configure(text=f"{ram_pct:.1f} %", text_color=color_ram)
        self.barra_ram.set(min(ram_pct / 100.0, 1.0))
        self.barra_ram.configure(progress_color=color_ram)
        self.lbl_ram_detalle.configure(
            text=f"{ram_usada} MB / {ram_total} MB ({ram_est})",
            text_color=color_ram
        )

        # --- Pintar datos de Red ---
        self.caja_red.configure(state="normal")
        self.caja_red.delete("0.0", "end")

        interfaces = metricas.get("interfaces_red", [])
        if interfaces:
            for item in interfaces:
                linea = f"• Interfaz: {item['interfaz']:<12} -> IP: {item['ip']}\n"
                self.caja_red.insert("end", linea)
        else:
            self.caja_red.insert("end", "No se detectaron interfaces de red IPv4 activas.")

        self.caja_red.configure(state="disabled")

    # 7. GESTIÓN DE ERRORES: Muestra el fallo en la cabecera sin tumbar la ventana
    def _mostrar_error(self, mensaje: str) -> None:
        self.btn_conectar.configure(state="normal", text="Reintentar Conexión")
        self.lbl_estado_conexion.configure(text=f"Error: {mensaje}", text_color="#E74C3C")

    # 8. CIERRE LIMPIO: Cierra la conexión SSH antes de destruir la ventana
    def _al_cerrar(self) -> None:
        if self.gestor_ssh:
            self.gestor_ssh.desconectar()
        self.destroy()
