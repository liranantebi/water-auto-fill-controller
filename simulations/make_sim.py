"""Turn the real main.yaml into a config for ESPHome's `host` platform.

Only pins and radio are replaced (tank pins publish on change, like the real
interrupt mode). Scripts, guards and timers are the real ones.
Usage: make_sim.py <main.yaml> <output.yaml> <node-name>
"""
import sys,re
src,dst,name=sys.argv[1:4]; s=open(src).read()
def cut(s,start,end):
    a=s.index(start); b=s.index(end,a); return s[:a]+s[b:]
s=s.replace("  name: ro-auto-refill\n",f"  name: {name}\n  includes: [sim.h]\n",1)
a=s.index("esp32:\n  variant"); b=s.index("logger:\n"); s=s[:a]+"host:\n\n"+s[b:]
if "debug:\n" in s: s=s.replace("debug:\n","",1)
a=s.index("zigbee:\n"); b=s.index("# --- Internal State Variables"); s=s[:a]+s[b:]
s=re.sub(r"^    report: \w+\n","",s,flags=re.M)
s=s.replace("id(zb).is_joined()","sim_joined()").replace("- zigbee.report: zb",'- logger.log: "SIM zigbee.report"')
# outputs
a=s.index("output:\n  - platform"); b=s.index("# --- Heartbeat",a)
outs="output:\n"+"".join(f"  - platform: template\n    id: {o}\n    type: binary\n    write_action:\n      - lambda: 'sim_out(\"{o}\", state);'\n" for o in ["rf_switch_enable","rf_antenna_select","onboard_user_led","led_refilling","led_fault"])
s=s[:a]+outs+"\n"+s[b:]
# edge-driven tank pins -> template sensors fed on change only, like interrupt mode
s=re.sub(r"  - platform: gpio\n    id: (tank_\w+)\n(.*?)    pin:\n      number: GPIO\d\n      mode: INPUT\n",r"  - platform: template\n    id: \1\n\2",s,flags=re.S)
HAS_BUTTON="id: boot_button" in s  # firmware 1.2.0 and later
s=re.sub(r"(    id: boot_button\n    internal: true\n)    pin:\n(?:      .*\n)+",r"\1",s).replace("  - platform: gpio\n    id: boot_button","  - platform: template\n    id: boot_button")
s=re.sub(r"  - platform: adc\n(.*?)    pin: GPIO0\n    attenuation: 12db\n",r"  - platform: template\n\1    lambda: 'return sim_volt();'\n",s,flags=re.S)
s=re.sub(r"  - platform: gpio\n    id: ro_valve\n(.*?)    pin: GPIO21\n",r"  - platform: template\n    id: ro_valve\n\1    optimistic: true\n",s,flags=re.S)
s=s.replace("interval:\n","""interval:
  - interval: 20ms
    then:
      - lambda: |-
          static int l=-1,h=-1,v=-1,k=-1; static std::string c;
          sim_read();
          if (sim().low!=l) { l=sim().low; id(tank_low_water).publish_state(l); }
          if (sim().high!=h) { h=sim().high; id(tank_high_water).publish_state(h); }
          if (sim().cmd!=c) { c=sim().cmd;
            if (c=="reset") id(reset_lockout).turn_on();
            if (c=="valve") id(ro_valve).turn_on();
            if (c=="disable") id(auto_refill_enabled).turn_off();
            if (c=="enable") id(auto_refill_enabled).turn_on();
            if (c=="t30") { auto y=id(max_fill_timeout).make_call(); y.set_value(30); y.perform(); }
            if (c=="cool0") { auto x=id(refill_cooldown_minutes).make_call(); x.set_value(0); x.perform(); } }
          if (id(ro_valve).state!=v) { v=id(ro_valve).state; ESP_LOGI("SIM","valve=%s", v?"OPEN":"closed"); }
          if (id(refill_lockout).state!=k) { k=id(refill_lockout).state; ESP_LOGI("SIM","lockout=%s", k?"ON":"off"); }
""",1)
if HAS_BUTTON: s=s.replace('          if (sim().cmd!=c) { c=sim().cmd;\n','          if (sim().cmd!=c) { c=sim().cmd; id(boot_button).publish_state(c=="hold");\n',1)
open(dst,"w").write(s)
