# Recycle workers gradually rather than letting a long-running process grow unbounded.
timeout = 30
graceful_timeout = 30
max_requests = 1000
max_requests_jitter = 200
control_socket_disable = True
