from services.core.runner import run

from .adapter import PaoDeAcucarAdapter

if __name__ == "__main__":
    run(PaoDeAcucarAdapter())
