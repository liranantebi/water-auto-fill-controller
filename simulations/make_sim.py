"""Turn the real main.yaml into a config for ESPHome's `host` platform.

Only pins and radio are replaced (tank pins publish on change, like the real
interrupt mode). Scripts, guards and timers are the real ones.
Usage: make_sim.py <main.yaml> <output.yaml> <node-name>
"""
import sys,re
src,dst,name=sys.argv[1:4]; s=open(src).read()
MAINT="id: maintenance_mode" in s  # firmware 1.3.0 and later
def cut(s,start,end):
    a=s.index(start); b=s.index(end,a); return s[:a]+s[b:]
s,n=re.subn(r"(?m)^  name: (?:water-auto-fill|ro-auto-refill)\n",f"  name: {name}\n  includes: [sim.h]\n",s,count=1)  # ro-auto-refill: before 1.3.2
assert n==1,"node name not found in main.yaml"
# The Zigbee join filter needs the real radio: leave it out
if "    - priority: 200\n" in s: s=cut(s,"    # Right after Zigbee has started","    - priority: -100\n")
# The 30 s wait after boot is skipped, except in scenarios that ask for it (SIM_BOOT_WAIT)
if "id: sensors_ready" in s:
    assert s.count("        - delay: 30s\n")==1,"expected exactly one 30 s boot wait in main.yaml"
    s=s.replace("        - delay: 30s\n","        - delay: !lambda 'return getenv(\"SIM_BOOT_WAIT\") ? 30000 : 0;'\n")
a=s.index("esp32:\n  variant"); b=s.index("logger:\n"); s=s[:a]+"host:\n\n"+s[b:]
if "debug:\n" in s: s=s.replace("debug:\n","",1)
a=s.index("zigbee:\n"); b=s.index("# --- Internal State Variables"); s=s[:a]+s[b:]
s=re.sub(r"^    report: \w+\n","",s,flags=re.M)
# Maintenance Mode: the network blocks were cut together with zigbee above. Fake Wi-Fi and the
# reset reason, and shorten the 15 min auto-off to 15 s.
if MAINT:
    for a,b in [("- wifi.enable:\n",'- logger.log: "wifi=on"\n'),("- wifi.disable:\n",'- logger.log: "wifi=off"\n'),
                ("(float) esp_reset_reason()","4.0f"),("- delay: 15min\n","- delay: 15s\n")]:
        assert s.count(a)==1,f"expected exactly one {a!r} in main.yaml"
        s=s.replace(a,b)
s=s.replace("id(zb).is_joined()","sim_joined()").replace("- zigbee.report: zb",'- logger.log: "SIM zigbee.report"')
# outputs
a=s.index("output:\n  - platform"); b=s.index("# --- Heartbeat",a)
outs="output:\n"+"".join(f"  - platform: template\n    id: {o}\n    type: binary\n    write_action:\n      - lambda: 'sim_out(\"{o}\", state);'\n" for o in ["rf_switch_enable","rf_antenna_select","onboard_user_led","led_refilling","led_fault"])
s=s[:a]+outs+"\n"+s[b:]
# edge-driven tank pins -> template sensors fed on change only, like interrupt mode
s=re.sub(r"  - platform: gpio\n    id: (tank_\w+)\n(.*?)    pin:\n      number: GPIO\d\n      mode: INPUT\n",r"  - platform: template\n    id: \1\n\2",s,flags=re.S)
HAS_BUTTON="id: boot_button" in s  # firmware 1.2.0 and later
s=re.sub(r"(    id: boot_button\n    internal: true\n)    pin:\n(?:      .*\n)+",r"\1",s).replace("  - platform: gpio\n    id: boot_button","  - platform: template\n    id: boot_button")
if "id: external_reset_button" in s:
    s=re.sub(r"(    id: external_reset_button\n    internal: true\n)    pin:\n(?:      .*\n)+",r"\1",s).replace("  - platform: gpio\n    id: external_reset_button","  - platform: template\n    id: external_reset_button")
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
if "id: external_reset_button" in s: s=s.replace('id(boot_button).publish_state(c=="hold");','id(boot_button).publish_state(c=="hold"); id(external_reset_button).publish_state(c=="exthold");',1)
if MAINT: s=s.replace('            if (c=="enable")','            if (c=="maint") id(maintenance_mode).turn_on();\n            if (c=="unmaint") id(maintenance_mode).turn_off();\n            if (c=="enable")',1).replace(
    '          if (id(refill_lockout).state!=k)','''          static float fc=-1,bc=-1,rr=-1,fd=-1;
          auto show=[](const char *n, float x, float &last) { if (!std::isnan(x) && x!=last) { last=x; ESP_LOGI("SIM","%s=%.1f",n,x); } };
          show("fault",id(fault_code_sensor).state,fc); show("boots",id(boot_count_sensor).state,bc);
          show("reset_reason",id(reset_reason_sensor).state,rr); show("filled",id(last_fill_duration).state,fd);
          if (id(refill_lockout).state!=k)''',1)
open(dst,"w").write(s)
