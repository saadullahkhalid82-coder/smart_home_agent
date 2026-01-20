import json
import time
import requests
from pathlib import Path
import ollama

DEVICE_POWER_WATTS = {
    "lights": 10,
    "fan": 75,
    "ac": 1500,
    "heater": 2000,
    "tv": 120,
    "washing_machine": 500
}

class Memory:
    def __init__(self):
        self.state = {}

    def set(self, device, value):
        self.state[device] = value

    def get(self, device):
        return self.state.get(device, "off")

class Preferences:
    def __init__(self):
        self.file = Path("preferences.json")
        self.data = self.load()

    def load(self):
        if self.file.exists():
            return json.loads(self.file.read_text())
        return {}

    def learn(self, key, value):
        self.data[key] = value
        self.file.write_text(json.dumps(self.data, indent=2))

class EnergyMonitor:
    def __init__(self, cost_per_kwh=0.20):
        self.device_start = {}
        self.energy = {}
        self.cost_per_kwh = cost_per_kwh

    def device_on(self, device):
        if device not in self.device_start:
            self.device_start[device] = time.time()

    def device_off(self, device):
        if device in self.device_start:
            duration = (time.time() - self.device_start[device]) / 3600
            watts = DEVICE_POWER_WATTS.get(device, 0)
            kwh = (watts * duration) / 1000
            self.energy[device] = self.energy.get(device, 0) + kwh
            del self.device_start[device]

    def report(self):
        text = "Energy usage summary:\n"
        total = 0
        for d, k in self.energy.items():
            text += f"{d}: {k:.3f} kWh\n"
            total += k
        text += f"Total cost: ${round(total * self.cost_per_kwh, 2)}"
        return text

class DeviceController:
    def execute(self, device, action):
        print(f"{device.upper()} -> {action.upper()}")

def get_weather():
    try:
        url = "https://api.open-meteo.com/v1/forecast?latitude=31.55&longitude=74.34&current_weather=true"
        data = requests.get(url, timeout=10).json()
        temp = data["current_weather"]["temperature"]
        condition = "normal"
        if temp > 30:
            condition = "hot"
        elif temp < 18:
            condition = "cold"
        return {"temperature": temp, "condition": condition}
    except:
        return {"temperature": 25, "condition": "normal"}

def ask_llm(prompt):
    try:
        r = ollama.chat(
            model="mistral",
            messages=[{"role": "user", "content": prompt}]
        )
        return r["message"]["content"]
    except:
        return "I’m here with you. How can I help?"

def has_control_intent(text):
    keywords = [
        "turn on", "turn off", "start", "stop",
        "lock", "unlock", "open", "close",
        "switch on", "switch off"
    ]
    return any(k in text.lower() for k in keywords)

def detect_actions(text):
    text = text.lower()
    devices = {
        "lights": ["light"],
        "fan": ["fan"],
        "ac": ["ac", "air conditioner"],
        "heater": ["heater"],
        "tv": ["tv"],
        "washing_machine": ["washing machine", "washer"],
        "door": ["door"]
    }
    actions = []
    for device, keys in devices.items():
        if any(k in text for k in keys):
            if device == "door":
                if "unlock" in text:
                    actions.append((device, "unlock"))
                elif "lock" in text:
                    actions.append((device, "lock"))
            else:
                if any(w in text for w in ["turn on", "start", "switch on"]):
                    actions.append((device, "on"))
                elif any(w in text for w in ["turn off", "stop", "switch off"]):
                    actions.append((device, "off"))
    return actions

class SmartHomeAgent:
    def __init__(self):
        self.memory = Memory()
        self.preferences = Preferences()
        self.energy = EnergyMonitor()
        self.devices = DeviceController()

    def llm_prompt(self, text, weather):
        return f"""
You are a friendly smart home assistant and a trusted partner to the user.

Rules you MUST follow:
- Never perform any action unless the user explicitly asks.
- Never assume user intent.
- You may suggest actions politely but must wait for confirmation.
- Respond warmly, clearly, and helpfully.

Context:
Weather: {weather}
Device states: {self.memory.state}

User said: "{text}"

Respond naturally and politely.
"""

    def handle(self, text):
        weather = get_weather()
        t = text.lower()

        if "energy" in t or "power usage" in t:
            return self.energy.report()

        if "i prefer" in t:
            if "warm" in t:
                self.preferences.learn("temp", "warm")
                return "Got it. I’ll remember you like a warm environment."
            if "cool" in t:
                self.preferences.learn("temp", "cool")
                return "Got it. I’ll remember you like a cool environment."

        if not has_control_intent(text):
            return ask_llm(self.llm_prompt(text, weather))

        actions = detect_actions(text)
        if not actions:
            return "I couldn’t identify a device command. Can you try again?"

        for device, action in actions:
            if action == "on":
                self.energy.device_on(device)
            if action == "off":
                self.energy.device_off(device)
            self.devices.execute(device, action)
            self.memory.set(device, action)

        return "Done. I’m here if you need anything else."

def main():
    agent = SmartHomeAgent()
    print("Smart Home Agent Ready")
    print("Type 'exit' to quit\n")
    while True:
        user = input("You: ")
        if user.lower() == "exit":
            break
        response = agent.handle(user)
        print("Agent:", response)

if __name__ == "__main__":
    main()
