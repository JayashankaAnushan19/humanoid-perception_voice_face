import sounddevice as sd

device_index = 16  # your Realtek mic
info = sd.query_devices(device_index)
print(info)
