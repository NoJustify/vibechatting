"""Вибирає модуль операційної системи. Спільний код імпортує лише його."""
import sys

if sys.platform == "win32":
    import winkeys as keys
    from windows import *  # noqa: F401,F403
else:
    import keys
    from linux import *  # noqa: F401,F403
