import os
import sys
import unittest
from unittest.mock import MagicMock, patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from controllers.actuator_manager import ActuatorManager
from controllers.motor_controller import MotorController
from controllers.state_manager import PanelState


class TestMotorController(unittest.TestCase):
    def test_turbine_pwm_scaled_to_75_percent_with_pigpio(self):
        mock_pi = MagicMock()
        mock_pi.connected = True
        mock_pigpio = MagicMock()
        mock_pigpio.OUTPUT = 1

        with patch("controllers.motor_controller.PIGPIO_AVAILABLE", True), patch(
            "controllers.motor_controller.pigpio", mock_pigpio, create=True
        ):
            mc = MotorController(pi_instance=mock_pi)
            mock_pi.set_PWM_dutycycle.reset_mock()

            # 100% logical speed -> 75.0% physical PWM (750 / 1000)
            mc.set_speed("turbine", 100.0)
            self.assertAlmostEqual(mc.current_speeds["turbine"], 75.0)
            mock_pi.set_PWM_dutycycle.assert_called_with(mc.MOTOR_PINS["turbine"], 750)

            # 50% logical speed -> 37.5% physical PWM (375 / 1000)
            mc.set_speed("turbine", 50.0)
            self.assertAlmostEqual(mc.current_speeds["turbine"], 37.5)
            mock_pi.set_PWM_dutycycle.assert_called_with(mc.MOTOR_PINS["turbine"], 375)

            # 0% logical speed -> 0% physical PWM (0 / 1000)
            mc.set_speed("turbine", 0.0)
            self.assertAlmostEqual(mc.current_speeds["turbine"], 0.0)
            mock_pi.set_PWM_dutycycle.assert_called_with(mc.MOTOR_PINS["turbine"], 0)

            # Pumps remain unscaled 1:1 (100% -> 1000 / 1000)
            mc.set_speed("pump_primary", 100.0)
            self.assertAlmostEqual(mc.current_speeds["pump_primary"], 100.0)
            mock_pi.set_PWM_dutycycle.assert_called_with(mc.MOTOR_PINS["pump_primary"], 1000)

    def test_actuator_manager_keeps_state_power_and_turbine_display_at_100_percent(self):
        am = ActuatorManager()
        try:
            state = PanelState()
            state.turbine_speed = 100.0
            state.thermal_kw = 300000.0

            am.update_actuators(state)

            # Physical motor gets 75%, while state telemetry for UI remains 100% / 300,000 kW
            self.assertAlmostEqual(am.motors.current_speeds["turbine"], 75.0)
            self.assertAlmostEqual(state.turbine_speed, 100.0)
            self.assertAlmostEqual(state.thermal_kw, 300000.0)
        finally:
            am.cleanup()


if __name__ == "__main__":
    unittest.main()
