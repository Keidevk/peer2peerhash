import socket
import os
import json
import sys
import time
import threading
import hashlib

# --- CONFIGURACIÓN INICIAL ---
tarea_actual = {
    "hash_objetivo": "827ccb0eea8a706c4c34a16891f84e7b", # MD5 de "12345"
    "alfabeto": "0123456789",
    "max_longitud": 5,
    "encontrado": False,
    "solucion": None
}

if len(sys.argv) > 1 and sys.argv[1] == "6767":
    port, portblind = 6767, 6969
else:
    port, portblind = 6969, 6767

skt = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
skt.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)

datos_dict = {
    "CPU": os.cpu_count(),
    "IP": socket.gethostbyname(socket.gethostname()),
    "Puerto": port,
    "Tarea": tarea_actual 
}
datos = json.dumps(datos_dict).encode('utf-8')

skt.bind(("0.0.0.0", port))
vecinos = {}
mi_id = f"{socket.gethostbyname(socket.gethostname())}:{port}"
rango_trabajo = {"inicio": 0, "fin": 0, "actualizado": False}

# --- FUNCIONES LÓGICAS ---

def numero_a_texto(n, alfabeto, longitud):
    base = len(alfabeto)
    resultado = []
    for _ in range(longitud):
        resultado.append(alfabeto[n % base])
        n //= base
    return "".join(reversed(resultado))

def divide_work(tarea):
    lista_nodos = list(vecinos.keys()) + [mi_id]
    lista_nodos.sort()
    mi_posicion = lista_nodos.index(mi_id)
    total_nodos = len(lista_nodos)
    total_combinaciones = len(tarea["alfabeto"]) ** tarea["max_longitud"]
    
    bloque = total_combinaciones // total_nodos
    inicio = mi_posicion * bloque
    fin = total_combinaciones if mi_posicion == total_nodos - 1 else (mi_posicion + 1) * bloque
    return inicio, fin

def crackear(inicio, fin, tarea):
    alfabeto, objetivo, longitud = tarea["alfabeto"], tarea["hash_objetivo"], tarea["max_longitud"]
    
    for i in range(inicio, fin):
        # Si entra o sale un vecino, esta bandera se activa y salimos para recalcular
        if rango_trabajo["actualizado"]:
            return None 
            
        intento = numero_a_texto(i, alfabeto, longitud)
        
        # EFECTO PARA EL VIDEO: Cada 5 intentos imprimimos y dormimos un poco
        if i % 5 == 0: 
            print(f"Brute-forcing: {intento}", end="\r")
            time.sleep(0.005) 
            
        if hashlib.md5(intento.encode()).hexdigest() == objetivo:
            return intento
    return None

# --- HILOS ---

def sendSignal():
    while True:
        skt.sendto(datos, ("255.255.255.255", portblind))
        time.sleep(5)

def delete_vecinos():
    while True:
        cambio = False
        for id_vecino in list(vecinos.keys()): 
            if vecinos[id_vecino]['last_seen'] + 14 < time.time():
                print(f"\n--- [-] VECINO DESCONECTADO: {id_vecino} ---")
                del vecinos[id_vecino]
                cambio = True
        if cambio:
            inicio, fin = divide_work(tarea_actual)
            rango_trabajo.update({"inicio": inicio, "fin": fin, "actualizado": True})
        time.sleep(5)

def hilo_manager_crackeo():
    # Inicialización para el primer arranque solo
    inicio, fin = divide_work(tarea_actual)
    rango_trabajo.update({"inicio": inicio, "fin": fin, "actualizado": True})
    
    while True:
        if not tarea_actual["encontrado"] and rango_trabajo["actualizado"]:
            rango_trabajo["actualizado"] = False
            print(f"\n[!] Rango asignado: {rango_trabajo['inicio']} a {rango_trabajo['fin']}")
            
            solucion = crackear(rango_trabajo['inicio'], rango_trabajo['fin'], tarea_actual)
            
            if solucion:
                print(f"\n¡¡SOLUCIÓN ENCONTRADA!!: {solucion}")
                tarea_actual["encontrado"] = True
                tarea_actual["solucion"] = solucion
                global datos
                datos_dict["Tarea"] = tarea_actual
                datos = json.dumps(datos_dict).encode('utf-8')
        time.sleep(1)

# --- INICIO ---
threading.Thread(target=delete_vecinos, daemon=True).start()
threading.Thread(target=sendSignal, daemon=True).start()
threading.Thread(target=hilo_manager_crackeo, daemon=True).start()

skt.settimeout(1.0)

try:
    while True:
        try:
            data, addr = skt.recvfrom(1024)
            msj = json.loads(data.decode('utf-8'))
            
            if msj["Tarea"]["encontrado"] and not tarea_actual["encontrado"]:
                print(f"\n--- [!] CLAVE ENCONTRADA POR OTRO: {msj['Tarea']['solucion']} ---")
                tarea_actual["encontrado"] = True
                continue

            if msj["Puerto"] == port: continue
            
            id_vecino = f"{msj['IP']}:{msj['Puerto']}"
            
            # --- CORRECCIÓN CRÍTICA ---
            # Solo si el vecino es NUEVO, disparamos el recálculo
            if id_vecino not in vecinos:
                print(f"\n--- [+] NUEVO VECINO: {id_vecino} ---")
                vecinos[id_vecino] = {"CPU": msj["CPU"], "last_seen": time.time()}
                
                inicio, fin = divide_work(tarea_actual)
                rango_trabajo.update({"inicio": inicio, "fin": fin, "actualizado": True})
            else:
                # Si ya existía, solo actualizamos su tiempo de vida
                vecinos[id_vecino]["last_seen"] = time.time()

        except socket.timeout:
            continue 
except KeyboardInterrupt:
    print("\nDeteniendo el nodo...")
finally:
    skt.close()