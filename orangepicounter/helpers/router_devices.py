import requests
import random

GET_ALL_DEVICES_FROM_ROUTER_DATA = (
    f"http://tendawifi.com/goform/getQos?random={random.random()}&modules=localhost%2ConlineList%2CmacFilter%2CguestList%2CwifiBasicCfg%2CwifiRelay%2CwifiGuest%2CproductInfo")

# Custom headers
headers = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.7",
    "Accept-Encoding": "gzip, deflate",
    "Accept-Language": "en-US,en;q=0.9",
    "Cache-Control": "max-age=0",
    "Connection": "keep-alive",
    "Cookie": "password=REDACTED_SECRET_2; bLanguage=en; ecos_pw=cvb:language=cn",
    "DNT": "1",
    "Host": "tendawifi.com",
    "Upgrade-Insecure-Requests": "1",
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/135.0.0.0 Safari/537.36"
}


def get_devices():
    try:
        # Send a GET request to the URL with custom headers
        response = requests.get(GET_ALL_DEVICES_FROM_ROUTER_DATA, headers=headers)

        # Check if the request was successful
        response.raise_for_status()

        # Convert the response to JSON
        json_data = response.json()
    except requests.exceptions.RequestException as e:
        print(f"Error: {e}")
        return []

    ip_hostname = []

    for entry in json_data.get("onlineList", []):
        hostname = entry.get("qosListHostname")
        list_remark = entry.get("qosListRemark")

        if hostname == "C100" and list_remark.startswith("SMK_C100"):
            ip_hostname.append((entry.get("qosListIP"), list_remark))

    return ip_hostname
