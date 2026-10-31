import re
file_path = 'plugins_func/functions/hass_init.py'
with open(file_path, 'r', encoding='utf-8') as f:
    content = f.read()

content = content.replace('deviceStr = plugins_config.get(config_source, {}).get("devices", "")',
                          'deviceStr = plugins_config.get(config_source, {}).get("devices", "")\n            if isinstance(deviceStr, list):\n                deviceStr = "\\n".join(deviceStr)')

with open(file_path, 'w', encoding='utf-8') as f:
    f.write(content)
print('Fixed hass_init.py!')
