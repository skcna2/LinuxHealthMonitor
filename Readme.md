# Linux Health Monitor (LHM)

Aplicación de escritorio en Python para monitorizar un servidor RHEL 10 de forma remota vía SSH.

## Tecnologías
- Python 3
- CustomTkinter (interfaz)
- Paramiko (SSH)
- SQLite (previsto para Incremento 2)

## Estado del Incremento 1
- [x] Conexión SSH
- [x] Lectura de CPU, RAM y red
- [x] Interfaz básica con datos en tiempo real

## Ejecución rápida
```bash
pip install -r requirements.txt
python main.py
