import socket, struct
s = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_UDP)
print("listening (all UDP) ...")
n = 0
while n < 30:
    pkt, _ = s.recvfrom(2048)
    ihl = (pkt[0] & 0x0F) * 4
    src = socket.inet_ntoa(pkt[12:16]); dst = socket.inet_ntoa(pkt[16:20])
    udp = pkt[ihl:]
    sport, dport = struct.unpack("!HH", udp[0:4])
    print(f"src={src}:{sport} dst={dst}:{dport}")
    n += 1
