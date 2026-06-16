import socket, struct
s = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_UDP)
print("listening for sACN (UDP 5568) ...")
n = 0
while n < 20:
    pkt, _ = s.recvfrom(2048)
    ihl = (pkt[0] & 0x0F) * 4
    src = socket.inet_ntoa(pkt[12:16])
    dst = socket.inet_ntoa(pkt[16:20])
    udp = pkt[ihl:]
    dport = struct.unpack("!H", udp[2:4])[0]
    if dport != 5568:
        continue
    payload = udp[8:]
    univ = struct.unpack("!H", payload[113:115])[0] if len(payload) > 115 else -1
    dmx = list(payload[125:129]) if len(payload) > 129 else []
    print(f"src={src} dst={dst} universe={univ} dmx[0:4]={dmx}")
    n += 1
