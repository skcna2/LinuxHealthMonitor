import threading
import customtkinter as ctk

from core.gestor_ssh import GestorSSH
from core.metricas_sistema import obtener_metricas_basicas

ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("blue")


class VentanaPrincipal(ctk.CTk):
    def __init__(self, gestor_ssh: GestorSSH):
        super().__init__()

        self.gestor_ssh = gestor_ssh

        self.title(f"Linux Health Monitor - {self.gestor_ssh.host}")
        self.geometry("760x520")
        self.minsize(680, 480)

        self._construir_interfaz()
        self.protocol("WM_DELETE_WINDOW", self._al_cerrar)

    def _construir_interfaz(self) -> None:
        self.grid_columnconfigure((0, 1), weight=1)
        self.grid_rowconfigure(2, weight=1)

        # --- CABECERA ---
        frame_superior = ctk.CTkFrame(self)
        frame_superior.grid(row=0, column=0, columnspan=2, padx=20, pady=(20, 10), sticky="ew")
        frame_superior.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(
            frame_superior,
            text="Linux Health Monitor",
            font=ctk.CTkFont(size=22, weight="bold")
        ).grid(row=0, column=0, padx=15, pady=(12, 2), sticky="w")

        self.lbl_estado_conexion = ctk.CTkLabel(
            frame_superior,
            text=f"Objetivo: {self.gestor_ssh.usuario}@{self.gestor_ssh.host} (Desconectado)",
            text_color="#A0A0A0",
            font=ctk.CTkFont(size=13)
        )
        self.lbl_estado_conexion.grid(row=1, column=0, padx=15, pady=(0, 12), sticky="w")

        self.btn_conectar = ctk.CTkButton(
            frame_superior,
            text="Conectar y Analizar",
            command=self._iniciar_actualizacion,
            width=160,
            height=38,
            font=ctk.CTkFont(size=14, weight="bold")
        )
        self.btn_conectar.grid(row=0, column=1, rowspan=2, padx=15, pady=12)

        # --- TARJETA CPU ---
        frame_cpu = ctk.CTkFrame(self)
        frame_cpu.grid(row=1, column=0, padx=(20, 10), pady=10, sticky="nsew")

        ctk.CTkLabel(
            frame_cpu, text="USO DE CPU", font=ctk.CTkFont(size=14, weight="bold"), text_color="#A0A0A0"
        ).pack(pady=(15, 5))

        self.lbl_cpu_valor = ctk.CTkLabel(frame_cpu, text="-- %", font=ctk.CTkFont(size=36, weight="bold"))
        self.lbl_cpu_valor.pack(pady=5)

        self.barra_cpu = ctk.CTkProgressBar(frame_cpu, width=220)
        self.barra_cpu.set(0)
        self.barra_cpu.pack(pady=8)

        self.lbl_cpu_estado = ctk.CTkLabel(frame_cpu, text="ESTADO: N/D", font=ctk.CTkFont(size=13, weight="bold"))
        self.lbl_cpu_estado.pack(pady=(5, 15))

        # --- TARJETA RAM ---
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

        # --- TARJETA RED ---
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

        self.caja_red = ctk.CTkTextbox(frame_red, font=ctk.CTkFont(family="Consolas", size=14))
        self.caja_red.grid(row=1, column=0, padx=15, pady=(0, 15), sticky="nsew")
        self.caja_red.insert("0.0", "Pulsa 'Conectar y Analizar' para obtener los datos del servidor...")
        self.caja_red.configure(state="disabled")

    def _obtener_color_estado(self, estado: str) -> str:
        return {"NORMAL": "#2ECC71", "ADVERTENCIA": "#F39C12", "CRITICO": "#E74C3C"}.get(estado, "#A0A0A0")

    def _iniciar_actualizacion(self) -> None:
        self.btn_conectar.configure(state="disabled", text="Consultando...")
        self.lbl_estado_conexion.configure(text="Estado: Conectando por SSH...", text_color="#F39C12")
        threading.Thread(target=self._tarea_obtener_datos, daemon=True).start()

    def _tarea_obtener_datos(self) -> None:
        if not self.gestor_ssh.cliente:
            ok, msg = self.gestor_ssh.conectar()
            if not ok:
                self.after(0, self._mostrar_error, msg)
                return

        metricas = obtener_metricas_basicas(self.gestor_ssh)
        self.after(0, self._actualizar_vista, metricas)

    def _actualizar_vista(self, metricas: dict) -> None:
        self.btn_conectar.configure(state="normal", text="Refrescar Métricas")

        if not metricas.get("exito"):
            self._mostrar_error(" | ".join(metricas.get("errores", ["Error desconocido"])))
            return

        self.lbl_estado_conexion.configure(text=f"Estado: Conectado a {self.gestor_ssh.host}", text_color="#2ECC71")

        # CPU
        cpu_pct = metricas.get("cpu_porcentaje", 0.0)
        cpu_est = metricas.get("cpu_estado", "N/D")
        color_cpu = self._obtener_color_estado(cpu_est)
        self.lbl_cpu_valor.configure(text=f"{cpu_pct:.1f} %", text_color=color_cpu)
        self.barra_cpu.set(min(cpu_pct / 100.0, 1.0))
        self.barra_cpu.configure(progress_color=color_cpu)
        self.lbl_cpu_estado.configure(text=f"ESTADO: {cpu_est}", text_color=color_cpu)

        # RAM
        ram_pct = metricas.get("ram_porcentaje", 0.0)
        ram_usada = metricas.get("ram_usada_mb", 0)
        ram_total = metricas.get("ram_total_mb", 0)
        ram_est = metricas.get("ram_estado", "N/D")
        color_ram = self._obtener_color_estado(ram_est)
        self.lbl_ram_valor.configure(text=f"{ram_pct:.1f} %", text_color=color_ram)
        self.barra_ram.set(min(ram_pct / 100.0, 1.0))
        self.barra_ram.configure(progress_color=color_ram)
        self.lbl_ram_detalle.configure(text=f"{ram_usada} MB / {ram_total} MB ({ram_est})", text_color=color_ram)

        # Red
        self.caja_red.configure(state="normal")
        self.caja_red.delete("0.0", "end")
        interfaces = metricas.get("interfaces_red", [])
        if interfaces:
            for item in interfaces:
                self.caja_red.insert("end", f"• Interfaz: {item['interfaz']:<12} -> IP: {item['ip']}\n")
        else:
            self.caja_red.insert("end", "No se detectaron interfaces de red IPv4 activas.")
        self.caja_red.configure(state="disabled")

    def _mostrar_error(self, mensaje: str) -> None:
        self.btn_conectar.configure(state="normal", text="Reintentar Conexión")
        self.lbl_estado_conexion.configure(text=f"Error: {mensaje}", text_color="#E74C3C")

    def _al_cerrar(self) -> None:
        if self.gestor_ssh:
            self.gestor_ssh.desconectar()
        self.destroy()