"""Python imports this by itself when it starts: on SIGUSR1, print what each thread is doing."""
import faulthandler
import signal

faulthandler.register(signal.SIGUSR1, all_threads=True)
