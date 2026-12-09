"""Command line: python -m logi_control <status|dpi|rate> ..."""
import argparse, json, sys
from . import features as fx, lighting as lt, scenes as sc
from .hidpp import open_devices, HidppError, F_BATTERY_VOLTAGE, F_DPI, F_REPORT_RATE


def pick(devices, needle):
    hits = [d for d in devices if needle.lower() in d.name.lower()] if needle else devices
    if not hits:
        sys.exit(f"No device matching {needle!r}. Found: {[d.name for d in devices]}")
    return hits


def status(devices):
    out = []
    for d in devices:
        item = {"name": d.name, "slot": d.index}
        for key, feat, fn in (("battery", F_BATTERY_VOLTAGE, fx.battery), ("dpi", F_DPI, fx.dpi_info),
                              ("report_rate", F_REPORT_RATE, fx.report_rates)):
            if d.supports(feat):
                try:
                    item[key] = fn(d)
                except HidppError as e:
                    item[key] = {"error": str(e)}
        out.append(item)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(prog="logi_control")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("status", help="battery, DPI and report rate of every device")
    p = sub.add_parser("dpi", help="show or set mouse DPI")
    p.add_argument("--device", default="mouse"); p.add_argument("--set", type=int)
    p = sub.add_parser("rate", help="show or set polling interval (ms)")
    p.add_argument("--device", default="mouse"); p.add_argument("--set", type=int)
    p = sub.add_parser("light", help="G915 lighting: solid R G B | off | cycle [speed_ms] | key KEY R G B")
    p.add_argument("mode"); p.add_argument("values", nargs="*"); p.add_argument("--device", default="g915")
    p = sub.add_parser("headset", help="headset sidetone LEVEL(0-100)")
    p.add_argument("action"); p.add_argument("value", nargs="*"); p.add_argument("--extra", default=None)
    p = sub.add_parser("audio", help="audio output: status | toggle | watch (auto-switch with the headset) | config")
    p.add_argument("action", nargs="?", default="status"); p.add_argument("--tray", action="store_true", help="gui: start hidden in the tray")
    p = sub.add_parser("gui", help="open the control window"); p.add_argument("--tray", action="store_true", help="start hidden in the tray")
    p = sub.add_parser("scene", help="scene list | scene apply NAME")
    p.add_argument("action"); p.add_argument("name", nargs="?")
    args = ap.parse_args(argv)
    if args.cmd == "gui":
        from .gui import main as gui_main
        sys.exit(gui_main(start_in_tray=args.tray))
    if args.cmd == "audio":
        from . import audio as au
        say2 = lambda m: print(m, file=sys.stderr, flush=True)
        try:
            if args.action == "config":
                say2(f"Settings file: {au.save_default_config()}  (edit it, then run again)"); return
            cfg = au.load_config()
            if args.action == "status": au.status(cfg, say2)
            elif args.action == "toggle": au.toggle(cfg, say2)
            elif args.action == "watch": au.watch(cfg, say2)
            elif args.action == "gui":
                from .audio_gui import main as agui
                sys.exit(agui(start_in_tray=args.tray))
            elif args.action == "install-shortcuts": au.install_shortcuts(say2)
            elif args.action == "install-autostart": au.install_autostart(say2)
            elif args.action == "remove-autostart": au.remove_autostart(say2)
            elif args.action == "install-service": au.install_service(say2)
            elif args.action == "remove-service": au.remove_service(say2)
            else: sys.exit("usage: audio status | toggle | watch | config | gui | install-shortcuts | install-autostart | install-service")
        except KeyboardInterrupt: say2("\nStopped.")
        except (RuntimeError, OSError, ValueError) as e: sys.exit(f"error (audio): {e}")
        return
    if args.cmd == "headset":
        from . import headset as hs
        say2 = lambda m: print(m, file=sys.stderr, flush=True)
        if args.action == "sweep":
            try: hs.sweep(say2)
            except (RuntimeError, OSError) as e: sys.exit(f"error (headset): {e}")
            say2("Sweep done. Tell Claude which levels you could hear."); return
        if args.action == "eq":
            nm = args.extra or (" ".join(args.value) if args.value else None)
            if nm in (None, "list"): print("\n".join(hs.eq_names())); return
            try: hs.set_eq(nm, say2)
            except (RuntimeError, ValueError, OSError) as e: sys.exit(f"error (headset): {e}")
            say2("Done."); return
        if args.action != "sidetone" or len(args.value) != 1 or not args.value[0].isdigit(): sys.exit("usage: headset sidetone LEVEL | headset sweep | headset eq NAME|5 numbers")
        try: hs.set_sidetone(int(args.value[0]), say2)
        except (RuntimeError, ValueError, OSError) as e: sys.exit(f"error (headset): {e}")
        print("Done.", file=sys.stderr); return
    if args.cmd == "scene" and args.action == "list":
        print("\n".join(sc.list_scenes())); return

    def say(m):
        print(m, file=sys.stderr, flush=True)
    say("Looking for devices (usually 10-30 seconds)...")
    devices, channels = open_devices(say, fast=True)
    say(f"Done scanning: {len(devices)} device(s). Reading values...")
    try:
        if args.cmd == "status":
            print(json.dumps(status(devices), indent=2))
        elif args.cmd == "dpi":
            d = pick(devices, args.device)[0]
            before = fx.dpi_info(d)
            if args.set:
                print(f"before: {before['current']} DPI")
                print(f"after:  {fx.set_dpi(d, args.set)} DPI")
            else:
                print(json.dumps(before, indent=2))
        elif args.cmd == "scene":
            allsc = sc.list_scenes()
            if args.action == "list":
                for n in allsc: print(n)
            elif args.action == "apply":
                if args.name not in allsc: sys.exit(f"no scene {args.name!r}; have: {', '.join(allsc)}")
                kb = next((x for x in devices if "G915" in x.name), None)
                ms = next((x for x in devices if "G502" in x.name), None)
                say(f"Applying scene {args.name}...")
                sc.apply(allsc[args.name], kb, ms, say)
                say("Done. Use light > release or reopen G HUB to restore.")
        elif args.cmd == "light":
            if args.mode in ("mouse", "keyboard"):
                args.device = "g502" if args.mode == "mouse" else "g915"
                args.mode, args.values = args.values[0], args.values[1:]
            d = pick(devices, args.device)[0]
            v = args.values
            say(f"Sending: light {args.mode} {' '.join(v)}  ->  {d.name}")
            if "G502" in d.name:
                if args.mode == "solid": say(f"  zones lit: {lt.mouse_solid(d, *map(int, v[:3]))}")
                elif args.mode == "off": say(f"  zones off: {lt.mouse_off(d)}")
                else: sys.exit("mouse modes: solid R G B | off")
                say("Done."); return
            if args.mode == "release":
                say(f"Control handed back to keyboard memory (mode now {lt.release(d)}).")
                return
            if args.mode != "release":
                try:
                    prev, cur = lt.host_mode(d)
                    say(f"Keyboard mode: was {prev} (1=built-in, 2=software), now {cur}")
                except HidppError as e:
                    say(f"Could not switch to software mode: {e}")
            if args.mode == "demo":
                import time
                steps = [("red", lambda: lt.solid(d, 255, 0, 0)), ("green", lambda: lt.solid(d, 0, 255, 0)),
                         ("blue", lambda: lt.solid(d, 0, 0, 255)), ("white", lambda: lt.solid(d, 255, 255, 255)),
                         ("key A = purple", lambda: lt.set_keys(d, {lt.key_id("A"): (160, 0, 255)})),
                         ("color cycle (8 s)", lambda: lt.cycle(d, 3000, 8, lambda f: say(f"      cycling... {int(f*100)}%"))), ("off", lambda: lt.off(d))]
                ok = 0
                for i, (label, fn) in enumerate(steps, 1):
                    bar = "#" * i + "." * (len(steps) - i)
                    try:
                        fn(); ok += 1; say(f"[{i}/{len(steps)}] [{bar}] {label}: OK"); time.sleep(2.5)
                    except HidppError as e:
                        say(f"[{i}/{len(steps)}] [{bar}] {label}: FAILED ({e})")
                say(f"Demo finished: {ok}/{len(steps)} steps worked. Reopen G HUB to restore your profile.")
                return
            if args.mode == "solid": lt.solid(d, *map(int, v[:3]))
            elif args.mode == "off": lt.off(d)
            elif args.mode == "cycle": lt.cycle(d, int(v[0]) if v else 5000, 10, lambda f: say(f"  cycling... {int(f*100)}%"))
            elif args.mode == "key": lt.set_keys(d, {lt.key_id(v[0]): tuple(map(int, v[1:4]))})
            else: sys.exit("modes: demo | release | solid R G B | off | cycle [speed_ms] | key KEY R G B")
            say("Done. (If nothing changed, close G HUB and try again.)")
        elif args.cmd == "rate":
            d = pick(devices, args.device)[0]
            before = fx.report_rates(d)
            if args.set:
                print(f"before: {before['current_ms']} ms")
                print(f"after:  {fx.set_report_rate(d, args.set)} ms")
            else:
                print(json.dumps(before, indent=2))
    except (HidppError, ValueError) as e:
        sys.exit(f"error ({args.cmd} {getattr(args, 'mode', '')}): {e}")
    finally:
        for c in channels:
            c.close()


if __name__ == "__main__":
    main()
