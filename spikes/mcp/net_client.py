import socket, statistics as st, subprocess, time
p = subprocess.Popen(["./net-probe.exe"], stderr=subprocess.PIPE)
port = int(p.stderr.readline()); s = socket.create_connection(("127.0.0.1", port), 5); s.settimeout(5)
s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
ts = []
for i in range(500):
    t = time.perf_counter(); s.sendall(b"ping%d" % i); assert s.recv(99) == b"ping%d" % i; ts.append((time.perf_counter() - t) * 1000)
s.close(); print("loopback TCP echo median ms", round(st.median(ts), 3), "rc", p.wait(5))
