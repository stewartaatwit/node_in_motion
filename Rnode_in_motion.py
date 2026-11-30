# -*- coding: utf-8 -*-
"""
Created on Wed Nov  4 00:12:39 2026

@author: stewarta6
"""

# -*- coding: utf-8 -*-
"""
Created on Mon Oct  5 10:23:18 2026

@author: ataly
"""

import socket
import threading
import json
import time
import uuid
from prompt_toolkit import prompt
from prompt_toolkit.patch_stdout import patch_stdout
import os
import tkinter as tk
from tkinter import filedialog
import hashlib 

DEFAULT_PORT = 50505
MAX_HOPS = 50


#UDP heartbeat settings
HEARTBEAT_INTERVAL = 3 #send a heartbeat every 5 seconds 
HEARTBEAT_TIMEOUT = 5 #Mark a neighbor dead after 15 seconds

#unique ID
NODE_ID = str(uuid.uuid4())



MY_NAME = input("Your unique name (example Salem-O): ").strip()

MY_PORT = int(input(f"Your listening port [{DEFAULT_PORT}]: ") or DEFAULT_PORT)

#collecting your neighbors
NUM_NEIGHBORS = int (input("How many neighbors do you have: "))
neighbors = {}

# A lock protects neighbor information shared between threads.
neighbors_lock = threading.Lock()

#populating a dictionary  with ip address, whether it is alive or not, and if its still alive
for i in range(NUM_NEIGHBORS):
    print("")
    name = input("Enter node name:")
    ip = input(f"Enter neighbor {i + 1} IP address: ")
    port = int(input(f"Enter neighbor {i + 1} port: "))
    print("\n")
    neighbors[name]= {
        "name" : name,
        "ip_addr": ip,
        "port": port,
        "status": "unknown",
        "last_seen": None,
        "destinations" : []
        }
      
    #how much neighbors do we have
print(f"Your node has {NUM_NEIGHBORS} neighbors")
print(neighbors)
#debugging tool
#for i in range(len(neighbors)):
 #   print(f"Neighbor{i+1}: {neighbors[i]}")
NEXT_IP =None
NEXT_PORT=None

node = {
      "node_id" : NODE_ID,
      "node_port" : MY_PORT,
      "neighbors" : neighbors
      }
# Get the primary next students IP and port
PRIMARY = input("Primary node:")

with neighbors_lock:
    for n in neighbors.values():
        if n["name"] == PRIMARY:
           NEXT_IP= n["ip_addr"]
           NEXT_PORT = n["port"]
           
if NEXT_IP is None:
    raise ValueError("Primary neighbor not found!")


# Routing Table Initialization

# Stores all possible routes to neighboring nodes.
routing_table = {}

# A lock protects routing table information shared between threads.
routing_table_lock = threading.Lock()

# Add every configured neighbor as a possible route.
for name, info in neighbors.items():

    routing_table[name] = {
        "ip_addr": info["ip_addr"],
        "port": info["port"],
        "status": "unknown",
        "last_seen": None,
        "is_primary": (
            info["ip_addr"] == NEXT_IP
            and info["port"] == NEXT_PORT
        ),
        "destinations": info["destinations"]
    }

print("\n===== ROUTING TABLE =====")

for name, route in routing_table.items():
    print(
        f"{name}: {route['ip_addr']}:{route['port']} | "
        f"Status: {route['status']} | "
        f"Primary: {route['is_primary']}"
    )


print("=====NODE INFORMATION=====" )
print(f"Node ID: {node['node_id']}")

print(f"Number of neighbors: {NUM_NEIGHBORS}")
i=1
for n in neighbors:
    print(f"Neighbor {i}: {n}")
    i=i+1

ready_event = threading.Event()

# UDP Heartbeat Functions

def listen_for_heartbeats():
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_sock:   
     udp_sock.bind(("0.0.0.0", MY_PORT))
     udp_sock.settimeout(0.5)
     print(f"UDP HEARTBEAT: Listening on port {MY_PORT}")
     
     
     while not stop_event.is_set():
         try:
             # Receive heartbeat data and the sender's address.
               data, addr = udp_sock.recvfrom(1024)
              # sender_ip= addr[0]
               # Convert the received bytes into a string.
               message = data.decode("utf-8").strip()

               # Expected format: HEARTBEAT|NodeName|Timestamp
             
               parts = message.split("|")
              
               if len(parts) != 3 or parts[0] != "HEARTBEAT":
                  continue

               sender_name = parts[1]

               # Find the neighbor that sent the heartbeat.
               if sender_name not in neighbors:
                   continue
               
               mark_neighbor_available(sender_name)
               
         except socket.timeout:
                continue

         except (OSError, UnicodeDecodeError) as error:
             
             if not stop_event.is_set():
                 
                 print("Heartbeat receiving error:", error)
    print("Heartbeat receiver stopped.")

               
                            
            
def send_heartbeats():
    """Send UDP heartbeat messages to all configured neighbors."""

    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_sock:
        
        announced_neighbors = set()
        while not stop_event.is_set():
            

     # Create a heartbeat message with our name and timestamp.
            message = (
               f"HEARTBEAT|{MY_NAME}|{time.time()}"
           ).encode("utf-8")

           # Make a safe copy of the neighbor information.
            with neighbors_lock:
               neighbor_list = list(neighbors.items())

           # Send the heartbeat to every neighbor.
            for name, info in neighbor_list:
                
                if stop_event.is_set():
                    break
                try:
                    destination = (
                       info["ip_addr"],
                       info["port"]
                   )
                    udp_sock.sendto(message, destination)
                    if name not in announced_neighbors:
                        print(f"HEARTBEATS BEING SENT TO {name}")
                        announced_neighbors.add(name)
                except OSError as error:
                     print(f"Could not send heartbeat to {name}: {error}")

           # Wait before sending the next heartbeat.
            stop_event.wait(HEARTBEAT_INTERVAL)
    print("Heartbeat sender stopped.")
    
    #checks every neighbor and updates status using node unavailble method to check if its still alive
def monitor_neighbors():
    while not stop_event.is_set():
        
        with neighbors_lock:
            neighbor_names = list(neighbors.keys())
        for name in neighbor_names:
            mark_neighbor_unavailable(name)
            
        stop_event.wait(2)
    print("Neighbor monitoring stopped.")
        
    #filtering method to find alive nodes
def active_neighbors():
    active_neighbors= {}
    with neighbors_lock:
        for n, status in neighbors.items():
            if status["status"]== "alive":
                active_neighbors[n]=status
    return active_neighbors

#set primary neighbor
def promote_backup():
    with routing_table_lock:

        # Find the current primary
        for name, info in routing_table.items():

            print("Current primary:", name, info["status"])
            #debugging
            for backup_name, backup_info in routing_table.items():
                print("Neighbor:", backup_name,
                      "Status:", backup_info["status"],
                      "Primary:", backup_info["is_primary"])
            if info["is_primary"] and info["status"] == "unavailable":

                # Find an available backup
                for backup_name, backup_info in routing_table.items():

                    if (
                        backup_info["status"] == "alive"
                        and not backup_info["is_primary"]
                    ):
                        backup_info["is_primary"] = True
                        info["is_primary"] = False

                        print(f"{backup_name} is now the primary!")
                        return

        print("No available backup neighbors.")
# Routing Funtions 
def get_next_hop(destination, attempted_neighbors=None):

    if attempted_neighbors is None:
        attempted_neighbors = set()

    with routing_table_lock:

        valid_routes = [
            (name, info)
            for name, info in routing_table.items()
            if info["status"] == "alive"
            and name not in attempted_neighbors
        ]

        # First choice: primary neighbor
        for name, info in valid_routes:
            if info["is_primary"]:
                return name, info

        # Second choice: another available neighbor
        for name, info in valid_routes:
            if not info["is_primary"]:
                return name, info

        return None
def mark_neighbor_unavailable(name):
    """Update both dictionaries when a neighbor fails."""

    with neighbors_lock:
        #does name exist
        if name not in neighbors:
            return
        
        if neighbors[name]["status"] == "unavailable":
            return
        last_seen= neighbors[name]["last_seen"]
        
        #havent received a heartbeat
        if last_seen is None:
            return
        
        elapsed_time = time.time()- last_seen
        
        if elapsed_time <= HEARTBEAT_TIMEOUT:
            return
        with routing_table_lock:
            neighbors[name]["status"] = "unavailable"
            if name in routing_table:
                routing_table[name]["status"] = "unavailable"
    print(f"HEARTBEAT LOST FROM {name}")
    print(f"{name} is now unavailable")
    promote_backup()

#update both dictionaries for when a node is alive
def mark_neighbor_available(name):
   with neighbors_lock:
        if name not in neighbors:
            return

        previous_status = neighbors[name]["status"]

        neighbors[name]["status"] = "alive"
        neighbors[name]["last_seen"] = time.time()

        if previous_status != "alive":
            print(f"{name} is alive")
            print(f"HEARTBEATS RECEIVED FROM {name}")

   with routing_table_lock:
       
       if name in routing_table:
           routing_table[name]["status"] = "alive"
           routing_table[name]["last_seen"] = time.time()
            
# TOKEN RECEIVING AND SENDING FUNCTIONS
def receive_json(conn):
    # Read the 4-byte header length
    header_length = receive_exactly(conn, 4)

    length = int.from_bytes(header_length, byteorder="big")

    if length <= 0 or length > 65536:
        raise ValueError("Invalid header length.")

    # Read the JSON header
    payload = receive_exactly(conn, length)

    return json.loads(payload.decode("utf-8"))

    
   

def send_token(token, attempted_neighbors=None):

    if attempted_neighbors is None:
        attempted_neighbors = set()

    if token["ttl"] <= 0:
        print("STOPPED: TTL reached zero.")
        return

    next_hop = get_next_hop(
        token["destination"],
        attempted_neighbors
    )

    if next_hop is None:
        print("REROUTING FAILED: No more valid routes.")
        return

    name, info = next_hop

    # Prepare token for forwarding.
    token["hops"] += 1
    token["ttl"] -= 1

    header = {
        "type": "token",
        "token": token
    }
    
    payload = json.dumps(header).encode("utf-8")
    header_length = len(payload).to_bytes(4, byteorder="big")

    print("")
    # Try connecting to the selected neighbor.
    for attempt in range(1, 6):
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
                client.settimeout(4)
                client.connect((info["ip_addr"], info["port"]))
                client.sendall(header_length + payload)
            print(f"FORWARDED to {name}")
            return

        except OSError as error:
            print(f"Attempt {attempt}/5 failed: {error}")
            time.sleep(2)

    print(f"BROKEN LINK: Could not reach {name}.")

    # Remember that this neighbor failed.
    attempted_neighbors.add(name)

    print("Searching for another valid route...")

    # Try another neighbor.
    send_token(token, attempted_neighbors)
     

def process_token(token):

    print("\nTOKEN RECEIVED")
    print("Message:", token["message"])

    # Prevent visiting the same node twice
    if MY_NAME in token["path"]:
        print("LOOP DETECTED: Token stopped.")
        return

    # Add this node to the route
    token["path"].append(MY_NAME)

    print("Route so far:", " -> ".join(token["path"]))

    # Check whether this node is the destination
    if token["destination"] == MY_NAME:
        print("\n*** DESTINATION REACHED! ***")
        print("Message:", token["message"])
        print("Route:", " -> ".join(token["path"]))
        print("File/message successfully delivered!")
        return

    send_token(token)

def select_file():
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)
    
    file_path = filedialog.askopenfilename(
        title="Select a file to send",
        filetypes=[
            ("All files", ".*"),
            ("PDF files", "*.pdf"),
            ("Image files", "*.png *.jpg *.jpeg"),
            ("HTML files", "*.html")
            ]
        )
    root.destroy()
    
    if not file_path:
        print("No file selected.")
        return None
    
    file_name= os.path.basename(file_path)
    file_size = os.path.getsize(file_path)
    
    print("\n===== FILE SELECTED =====")
    print("File name:", file_name)
    print("File location:", file_path)
    print("File size:", file_size, "bytes")

    return file_path
#preparing file for transfer
def prepare_file(selected_file):
    with open(selected_file, "rb") as file:
        file_data = file.read()
        file_hash = hashlib.sha256(file_data).hexdigest()
    
    file_metadata= {
        "filename": os.path.basename(selected_file),
        "filesize": len(file_data),
        "file_hash": file_hash
        }
    return file_data, file_metadata


def send_file(selected_file, destination, header=None, attempted_neighbors=None):

    if attempted_neighbors is None:
        attempted_neighbors = set()

    # Prepare the original file or read the saved intermediate copy
    if header is None:
        file_data, file_metadata = prepare_file(selected_file)

        header = {
            "type": "file",
            "metadata": file_metadata,
            "origin": MY_NAME,
            "destination": destination,
            "path": [MY_NAME],
            "hops": 0,
            "ttl": MAX_HOPS
        }

    else:
        with open(selected_file, "rb") as file:
            file_data = file.read()

        file_metadata = header["metadata"]

        if len(file_data) != file_metadata["filesize"]:
            print("File size does not match original metadata.")
            return False

        header = dict(header)
        
    attempted_neighbors.update(header["path"])

    # Find the next available neighbor
    while True:

        if header["ttl"] <= 0:
            print("Maximum hops reached.")
            return False

        next_hop = get_next_hop(destination, attempted_neighbors)

        if next_hop is None:
            print("REROUTING FAILED.")
            return False

        name, info = next_hop

        outgoing_header = dict(header)
        outgoing_header["path"] = list(header["path"])
        outgoing_header["path"].append(name)
        outgoing_header["hops"] = header["hops"] + 1
        outgoing_header["ttl"] = header["ttl"] - 1

        payload = json.dumps(outgoing_header).encode("utf-8")
        header_length = len(payload).to_bytes(4, "big")

        for attempt in range(1, 6):

            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:

                    client.settimeout(4)
                    client.connect((info["ip_addr"], info["port"]))

                    # Send header first
                    client.sendall(header_length + payload)

                    # Send file in chunks
                    start = 0

                    while start < len(file_data):
                        file_chunk = file_data[start:start + 1024]

                        client.sendall(file_chunk)

                        start += 1024

                print(f"FILE FORWARDED TO {name}")
                return True

            except OSError as error:
                print(f"Attempt {attempt}/5 failed: {error}")
                time.sleep(2)

        print(f"BROKEN LINK: Could not reach {name}.")
        attempted_neighbors.add(name)
        print("Primary neighbor unavailable. Now rerouting to next available node...")

    

def receive_file(conn, header):
    
    metadata = header["metadata"]

    filename = os.path.basename(metadata["filename"])
    filesize = metadata["filesize"]
    expected_hash = metadata["file_hash"]

    received_size = 0

   # Receive and save the file
    with open(filename, "wb") as file:
        

        while received_size < filesize:

            chunk = conn.recv(min(1024, filesize - received_size))

            if not chunk:
                print("File transfer ended unexpectedly.")
                return False

            file.write(chunk)
            received_size += len(chunk)

   # Calculate SHA-256
    with open(filename, "rb") as file:
        received_data = file.read()

    received_hash = hashlib.sha256(received_data).hexdigest()

   # Verify integrity
    if received_hash != expected_hash:
        print("SHA-256 verification failed!")

        send_ack(header["origin"], False)
        return False

    print("SHA-256 verification successful!")

   # Check whether this is the final destination
    if header["destination"] == MY_NAME:

        print("FILE REACHED FINAL DESTINATION!")

        return send_ack(header["origin"], True)

    else:

        print("Intermediate node: forwarding file...")

        return send_file(
            filename,
            header["destination"],
            header=header
        )

    


def send_ack(original_sender, verified, ack=None, attempted_neighbors=None):

    if attempted_neighbors is None:
        attempted_neighbors = set()

    # Create a new ACK only at the node that verified the file
    if ack is None:

        ack = {
            "type": "ack",
            "origin": MY_NAME,
            "destination": original_sender,
            "verified": verified,
            "path": [MY_NAME],
            "hops": 0,
            "ttl": MAX_HOPS
        }

    else:
        ack = dict(ack)
        ack["path"] = list(ack["path"])

    while True:

        if ack["ttl"] <= 0:
            print("ACK FAILED: Maximum hops reached.")
            return False

        next_hop = get_next_hop(original_sender, attempted_neighbors)

        if next_hop is None:
            print("ACK FAILED: No more valid routes.")
            return False

        name, info = next_hop

        outgoing_ack = dict(ack)
        outgoing_ack["path"] = list(ack["path"])
        outgoing_ack["path"].append(name)
        outgoing_ack["hops"] = ack["hops"] + 1
        outgoing_ack["ttl"] = ack["ttl"] - 1

        payload = json.dumps(outgoing_ack).encode("utf-8")
        header_length = len(payload).to_bytes(4, "big")

        for attempt in range(1, 6):

            try:
                with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:

                    client.settimeout(4)
                    client.connect((info["ip_addr"], info["port"]))

                    client.sendall(header_length + payload)

                print(f"ACK FORWARDED TO {name}")
                return True

            except OSError as error:
                print(f"ACK attempt {attempt}/5 failed: {error}")
                time.sleep(2)

        print(f"BROKEN LINK: Could not reach {name}.")
        attempted_neighbors.add(name)
            
def receive_exactly(conn,size):
    data = b""

    while len(data) < size:
        chunk = conn.recv(size - len(data))

        if not chunk:
            raise ConnectionError("Connection closed unexpectedly.")

        data += chunk

    return data

   


    


def listen_forever():

    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as server:

        server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        server.bind(("0.0.0.0", MY_PORT))
        server.listen(30)

        print(f"READY: {MY_NAME} is listening on port {MY_PORT}")
        ready_event.set()

        while True:

            conn, addr = server.accept()

            with conn:

                try:
                    header = receive_json(conn)

                    if header["type"] == "token":

                        process_token(header["token"])

                    elif header["type"] == "file":

                        success = receive_file(conn, header)

                        if success:
                            print("File received and processed.")

                    elif header["type"] == "ack":

                        if header["destination"] == MY_NAME:

                            print("ACK RECEIVED FROM FINAL DESTINATION!")

                            if header["verified"]:
                                print("FILE SUCCESSFULLY DELIVERED AND VERIFIED!")
                            else:
                                print("FILE VERIFICATION FAILED!")

                        else:

                            print("Forwarding ACK...")

                            send_ack(
                                header["destination"],
                                header["verified"],
                                ack=header
                            )

                except (
                    json.JSONDecodeError,
                    UnicodeDecodeError,
                    ValueError,
                    ConnectionError,
                    OSError,
                    KeyError
                ) as error:

                    print("Message processing error:", error)

def create_new_token(message, destination):
    return {
        "token_id": uuid.uuid4().hex[:8],
        "origin": MY_NAME,
        "message": message,
        "destination": destination,
        "path": [MY_NAME],
        "hops": 0,
        "ttl": MAX_HOPS,
        "started_at": time.time()
    }
stop_event = threading.Event()

listener = threading.Thread(target=listen_forever, daemon=True)

receiver_thread = threading.Thread(
    target=listen_for_heartbeats,
    daemon=True
)
monitoring_thread= threading.Thread(target = monitor_neighbors, daemon=True)

sender_thread = threading.Thread(
    target=send_heartbeats,
    daemon=True
)

listener.start()
ready_event.wait()
receiver_thread.start()
sender_thread.start()
monitoring_thread.start()


print("\nYour node is ready.")
print("Do not send until the instructor says GO.")
with patch_stdout():
     
    while True:
        command = prompt("\nType SEND, FILE or QUIT: ").strip().upper()
    
        if command == "SEND":
            message = prompt("Message to send: ").strip()
            destination = prompt("/nEnter destination node: ").strip()
            
        
    
            
            if message and destination:
                send_token(create_new_token(message,destination))
            else:
                print("Message and destination cannot be empty.")
        elif command == "FILE":
            selected_file = select_file()
            
            if selected_file:
                print("File is ready for transfer")
                destination = prompt("Enter destination node: ").strip().upper()
                if not destination:
                    print("Destination cannot be empty.")
                    continue


                confirmation = prompt("Start sending this file? (YES/NO): ").strip().upper()
                if confirmation == "YES":
                    print("Starting file transfer...")
                    success = send_file(selected_file, destination)
                    if success:
                        print("File bytes sent to the next hop.")
        
                else:
                    print("File transfer cancelled.")
        
        elif command == "QUIT":
            print("Closing node.")
            stop_event.set()
            break
    
        else:
            prompt("Please type SEND or QUIT.")
