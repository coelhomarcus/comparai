from services.core.runner import run

from .adapter import AtacadaoAdapter

if __name__ == "__main__":
    run(AtacadaoAdapter())
