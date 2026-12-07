from services.core.runner import run

from .adapter import CarrefourAdapter

if __name__ == "__main__":
    run(CarrefourAdapter())
