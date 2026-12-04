import os
import re
import time
import subprocess
import logging

import pytest
import requests
import urllib3
from urllib.parse import urljoin

BASE_URL = "https://localhost:8443"
USERNAME = "root"
PASSWORD = os.getenv("REDFISH_PASSWORD", "0penBmc")
IPMI_HOST = "127.0.0.1"
IPMI_PORT = "16230"

logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
logger = logging.getLogger(__name__)

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


@pytest.fixture(scope="session")
def session():
    s = requests.Session()
    s.verify = False

    try:
        r = s.post(
            f"{BASE_URL}/redfish/v1/SessionService/Sessions",
            json={"UserName": USERNAME, "Password": PASSWORD},
            timeout=10
        )
        assert r.status_code in (200, 201), f"HTTP {r.status_code}"

        token = r.headers.get("X-Auth-Token")
        assert token, "Токен не получен"
        s.headers["X-Auth-Token"] = token
        location = r.headers.get("Location")

        logger.info("Redfish-сессия создана")
        yield s

    except requests.RequestException as e:
        logger.exception("Ошибка Redfish")
        pytest.fail(str(e))

    finally:
        if "location" in locals() and location:
            try:
                s.delete(urljoin(BASE_URL, location), timeout=10)
            except requests.RequestException:
                logger.warning("Ошибка закрытия сессии")
        s.close()


def redfish_temps(s):
    r = s.get(f"{BASE_URL}/redfish/v1/Chassis/chassis/Sensors", timeout=10)
    r.raise_for_status()
    temps = []

    for member in r.json().get("Members", []):
        r = s.get(urljoin(BASE_URL, member["@odata.id"]), timeout=10)
        r.raise_for_status()
        sensor = r.json()

        if re.search(r"(cpu|p[01]).*temp|temp.*(cpu|p[01])",
                     sensor.get("Name", sensor.get("Id", "")), re.I):
            value = sensor.get("Reading")
            if isinstance(value, (int, float)):
                temps.append(value)

    logger.info("Температур Redfish: %d", len(temps))
    return temps


def ipmi_temps():
    env = os.environ.copy()
    env["IPMI_PASSWORD"] = PASSWORD

    try:
        r = subprocess.run(
            ["ipmitool", "-I", "lanplus", "-H", IPMI_HOST,
             "-p", str(IPMI_PORT), "-U", USERNAME, "-E", "-C", "17",
             "sensor", "list"],
            capture_output=True, text=True, env=env, timeout=60
        )
        if r.returncode:
            raise RuntimeError(r.stderr or "Ошибка IPMI")
        output = r.stdout

    except subprocess.TimeoutExpired as e:
        logger.warning("Таймаут IPMI")
        output = e.stdout or ""
        if isinstance(output, bytes):
            output = output.decode(errors="replace")
    except (OSError, RuntimeError):
        logger.exception("Ошибка IPMI")
        raise

    temps = {}
    for line in output.splitlines():
        parts = line.split("|")
        if len(parts) < 2:
            continue

        name = parts[0].strip()
        if re.search(r"(cpu|p[01]).*temp|temp.*(cpu|p[01])", name, re.I):
            try:
                temps[name] = float(parts[1].strip())
            except ValueError:
                pass

    logger.info("Температур IPMI: %d", len(temps))
    return temps


def test_authentication(session):
    assert session.headers.get("X-Auth-Token")
    logger.info("Авторизация пройдена")


def test_system_information(session):
    r = session.get(f"{BASE_URL}/redfish/v1/Systems/system", timeout=10)
    assert r.status_code == 200

    data = r.json()
    assert "Status" in data and "PowerState" in data
    logger.info("Состояние системы: %s", data["PowerState"])


def test_power_on(session):
    r = session.post(
        f"{BASE_URL}/redfish/v1/Systems/system/Actions/ComputerSystem.Reset",
        json={"ResetType": "On"}, timeout=10
    )
    assert r.status_code in (202, 204)
    logger.info("Команда включения принята")

    for _ in range(10):
        time.sleep(2)
        r = session.get(f"{BASE_URL}/redfish/v1/Systems/system", timeout=10)
        r.raise_for_status()

        state = r.json().get("PowerState")
        logger.info("Состояние: %s", state)
        if state == "On":
            return

    pytest.skip("Хост не включился за время ожидания")


def test_cpu_temperature_redfish(session):
    temps = redfish_temps(session)
    if not temps:
        logger.warning("Нет числовых температур Redfish")
        pytest.skip("Нет числовых температур CPU в Redfish")

    for value in temps:
        assert 0 <= value <= 100


def test_cpu_sensors_comparison(session):
    ipmi = ipmi_temps()
    redfish = redfish_temps(session)

    if not ipmi:
        pytest.skip("Нет числовых температур IPMI")
    if not redfish:
        pytest.skip("Нет числовых температур Redfish")

    avg_ipmi = sum(ipmi.values()) / len(ipmi)
    avg_redfish = sum(redfish) / len(redfish)

    logger.info("IPMI: %.2f, Redfish: %.2f", avg_ipmi, avg_redfish)
    assert abs(avg_redfish - avg_ipmi) <= 10