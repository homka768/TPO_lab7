import urllib3
from locust import HttpUser, task, between

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

class OpenBMCUser(HttpUser):
    """Класс нагрузки для тестирования OpenBMC Redfish API."""
    host = "https://localhost:8443"
    wait_time = between(1, 2)

    def on_start(self):
        self.client.auth = ("root", "0penBmc")
        self.client.verify = False

    @task(1)
    def get_system_info(self):
        """Запрос на получение общей информации о системе."""
        with self.client.get(
            "/redfish/v1/Systems/system",
            name="OpenBMC: System Info",
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"Ошибка получения System Info: HTTP {response.status_code}")

    @task(1)
    def get_power_state(self):
        """Запрос и проверка состояния питания (PowerState)."""
        with self.client.get(
            "/redfish/v1/Systems/system",
            name="OpenBMC: PowerState",
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                data = response.json()
                power_state = data.get("PowerState")
                if power_state is not None:
                    response.success()
                else:
                    response.failure("Поле PowerState отсутствует в ответе")
            else:
                response.failure(f"Ошибка проверки PowerState: HTTP {response.status_code}")


class PublicApiUser(HttpUser):
    """Класс нагрузки для тестирования публичных API (JSONPlaceholder и wttr.in)."""
    host = "https://jsonplaceholder.typicode.com"
    wait_time = between(1, 2)

    @task(1)
    def get_posts(self):
        """Запрос списка постов на JSONPlaceholder."""
        with self.client.get(
            "/posts",
            name="JSONPlaceholder: /posts",
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"JSONPlaceholder error: HTTP {response.status_code}")

    @task(1)
    def get_weather(self):
        """Запрос погоды в Новосибирске на wttr.in."""
        with self.client.get(
            "https://wttr.in/Novosibirsk?format=j1",
            name="wttr.in: Novosibirsk weather",
            catch_response=True,
        ) as response:
            if response.status_code == 200:
                response.success()
            else:
                response.failure(f"wttr.in error: HTTP {response.status_code}")