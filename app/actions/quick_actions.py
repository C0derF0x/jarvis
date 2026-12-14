
import os
import ctypes


class QuickActions:

    # ==========================================
    # VOLUME CONTROL
    # ==========================================

    def _get_volume_interface(self):
        """
        Supports both newer and older pycaw versions.
        """

        from pycaw.pycaw import AudioUtilities

        devices = AudioUtilities.GetSpeakers()

        # Newer pycaw versions
        if hasattr(devices, "EndpointVolume"):
            return devices.EndpointVolume

        # Older pycaw versions
        from ctypes import POINTER, cast
        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import IAudioEndpointVolume

        interface = devices.Activate(
            IAudioEndpointVolume._iid_,
            CLSCTX_ALL,
            None
        )

        return cast(
            interface,
            POINTER(IAudioEndpointVolume)
        )

    def get_volume(self):
        try:
            volume = self._get_volume_interface()
            return round(
                volume.GetMasterVolumeLevelScalar() * 100
            )

        except Exception as error:
            raise Exception(f"Could not get volume: {error}")

    def set_volume(self, value):
        try:
            value = max(0, min(100, int(value)))

            volume = self._get_volume_interface()

            volume.SetMasterVolumeLevelScalar(
                value / 100,
                None
            )

            return f"Volume set to {value}%."

        except Exception as error:
            return f"Could not set volume: {error}"

    def increase_volume(self, amount=10):
        try:
            current = self.get_volume()
            new_volume = min(100, current + int(amount))

            return self.set_volume(new_volume)

        except Exception as error:
            return f"Could not increase volume: {error}"

    def decrease_volume(self, amount=10):
        try:
            current = self.get_volume()
            new_volume = max(0, current - int(amount))

            return self.set_volume(new_volume)

        except Exception as error:
            return f"Could not decrease volume: {error}"

    def mute_volume(self):
        try:
            volume = self._get_volume_interface()
            volume.SetMute(1, None)

            return "Volume muted."

        except Exception as error:
            return f"Could not mute volume: {error}"

    def unmute_volume(self):
        try:
            volume = self._get_volume_interface()
            volume.SetMute(0, None)

            return "Volume unmuted."

        except Exception as error:
            return f"Could not unmute volume: {error}"

    def toggle_mute(self):
        try:
            volume = self._get_volume_interface()

            current_mute = volume.GetMute()

            if current_mute:
                volume.SetMute(0, None)
                return "Volume unmuted."

            volume.SetMute(1, None)
            return "Volume muted."

        except Exception as error:
            return f"Could not toggle mute: {error}"

    # ==========================================
    # BRIGHTNESS CONTROL
    # ==========================================

    def get_brightness(self):
        try:
            import screen_brightness_control as sbc

            brightness = sbc.get_brightness()

            if isinstance(brightness, list):
                brightness = brightness[0]

            return int(brightness)

        except Exception as error:
            raise Exception(f"Could not get brightness: {error}")

    def set_brightness(self, value):
        try:
            import screen_brightness_control as sbc

            value = max(0, min(100, int(value)))

            sbc.set_brightness(value)

            return f"Brightness set to {value}%."

        except Exception as error:
            return f"Could not set brightness: {error}"

    def increase_brightness(self, amount=10):
        try:
            current = self.get_brightness()
            new_brightness = min(100, current + int(amount))

            return self.set_brightness(new_brightness)

        except Exception as error:
            return f"Could not increase brightness: {error}"

    def decrease_brightness(self, amount=10):
        try:
            current = self.get_brightness()
            new_brightness = max(0, current - int(amount))

            return self.set_brightness(new_brightness)

        except Exception as error:
            return f"Could not decrease brightness: {error}"

    # ==========================================
    # APPLICATIONS
    # ==========================================

    def open_apps(self):
        try:
            os.startfile("shell:AppsFolder")

            return "Opening installed applications."

        except Exception as error:
            return f"Could not open applications: {error}"

    # ==========================================
    # GAMES
    # ==========================================

    def open_games(self):
        try:
            os.startfile("xbox:")

            return "Opening Xbox."

        except Exception:
            try:
                os.startfile("ms-gamebar:")

                return "Opening Xbox Game Bar."

            except Exception as error:
                return f"Could not open games: {error}"

    # ==========================================
    # LOCK COMPUTER
    # ==========================================

    def lock_pc(self):
        try:
            ctypes.windll.user32.LockWorkStation()

            return "Locking your computer."

        except Exception as error:
            return f"Could not lock computer: {error}"