import os


def env_bool(name: str, default: bool = False):
    valor = os.environ.get(name)
    if valor is None:
        return default
    return valor.strip().lower() in ("true", "1", "yes", "on")


def hosts_from_env(name: str, default):
    return [
        host.strip()
        for host in os.environ.get(name, default).split(',')
        if host.strip()
    ]


def required_env(name: str):
    valor = os.environ.get(name)
    if not valor:
        raise RuntimeError(f"Falta la variable de entorno {name}")
    return valor


def csrf_origins(hosts: list[str], scheme: str = "https") -> list[str]:
    return [f"{scheme}://{host}" for host in hosts if host.strip() not in ("", "*")]
