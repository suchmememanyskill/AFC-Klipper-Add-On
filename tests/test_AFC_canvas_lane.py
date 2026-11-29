from __future__ import annotations

from unittest.mock import ANY, MagicMock, call

import pytest

from extras.AFC_canvas_lane import AFCCanvasLane
from extras.AFC_lane import AFCHomingPoints, AFCLane, AFCMoveWarning, SpeedMode
from tests.conftest import MockAFC, MockConfig, MockLogger, MockPrinter, MockReactor


def _make_canvas_lane(name="lane1"):
    lane = AFCCanvasLane.__new__(AFCCanvasLane)
    afc = MockAFC()
    afc.tool_cut = True
    afc.park = True
    afc.form_tip = False
    afc.tool_cut_cmd = "AFC_CUT"
    afc.park_cmd = "AFC_PARK"
    afc.form_tip_cmd = "AFC"
    afc.tool_max_unload_attempts = 4
    afc._check_extruder_temp = MagicMock(return_value=False)
    afc.move_e_pos = MagicMock()
    afc.error.handle_lane_failure = MagicMock()
    reactor = MockReactor()
    printer = MockPrinter(afc=afc)

    lane.printer = printer
    lane.afc = afc
    lane.logger = MockLogger()
    lane.reactor = reactor
    lane.name = name
    lane.unit_obj = MagicMock()
    lane.unit_obj.select_lane = MagicMock()
    lane.unit_obj.move_to_hub = MagicMock(return_value=(True, 10.0, AFCMoveWarning.NONE))
    lane.unit_obj.lane_unloading = MagicMock()
    lane.unit_obj.cutter_sensor_state = False
    lane.hub_obj = None
    lane.canvas_motor = MagicMock()
    lane.canvas_motor.active = False
    lane.red_led_pin = MagicMock()
    lane.white_led_pin = MagicMock()
    lane.short_move_dis = 5.0
    lane.short_moves_speed = 20.0
    lane.short_moves_accel = 400.0
    lane.long_moves_speed = 80.0
    lane.long_moves_accel = 400.0
    lane.tool_load_sync_speed_offset = 4.0
    lane.tool_unload_sync_speed_offset = 6.0
    lane.tool_unload_lane_extra_distance = 7.0
    lane.tool_unload_lane_extra_speed = 18.0
    lane.disengage_distance = 2.0
    lane.dist_hub = 100.0
    lane.loaded_to_hub = False
    lane._load_state = True
    lane.buffer_obj = MagicMock()
    lane.endstops = {}
    lane.only_lane = True
    lane.extruder_obj = MagicMock()
    lane.extruder_obj.name = "extruder"
    lane.extruder_obj.tool_load_speed = 25.0
    lane.extruder_obj.tool_unload_speed = 20.0
    lane.extruder_obj.tool_stn = 72.0
    lane.extruder_obj.tool_stn_unload = 40.0
    lane.extruder_obj.tool_sensor_after_extruder = 12.0
    lane.extruder_obj.tool_end = None
    lane.extruder_obj.tool_end_state = False
    lane.extruder_obj.estats = MagicMock()
    lane.get_speed_accel = MagicMock(side_effect=lambda mode: (30.0, 300.0))
    lane.move_advanced = MagicMock()
    lane.disable_buffer = MagicMock()
    lane.select_lane = MagicMock()
    lane.do_enable = AFCCanvasLane.do_enable.__get__(lane, AFCCanvasLane)
    lane._last_odometer_state = False
    lane.odometer_count = 0
    lane.last_odometer_eventtime = None
    lane.odometer_poll_interval = AFCCanvasLane.DEFAULT_ODOMETER_POLL_INTERVAL
    lane.odometer_load_threshold = AFCCanvasLane.DEFAULT_ODOMETER_LOAD_THRESHOLD
    lane.load_to_toolhead_timeout = AFCCanvasLane.DEFAULT_LOAD_TO_TOOLHEAD_TIMEOUT
    lane.extruder_feed_timeout = AFCCanvasLane.DEFAULT_EXTRUDER_FEED_TIMEOUT
    lane.load_attempts = AFCCanvasLane.DEFAULT_LOAD_ATTEMPTS
    lane.load_recovery_retract_distance = AFCCanvasLane.DEFAULT_LOAD_RECOVERY_RETRACT_DISTANCE
    lane.odometer_mm_per_pulse = 0.5
    lane.drv8833_object_name = "drv8833 lane1"
    lane.connect_done = True
    lane.unit = "CANVAS_1"
    lane.hub = "hub"
    lane.extruder_name = "extruder"
    lane.buffer_name = None
    lane.index = 1
    lane.map = "T0"
    lane.prep_state = True
    lane.tool_loaded = False
    lane._material = None
    lane.remember_spool = False
    lane.spool_id = None
    lane.color = None
    lane.weight = 0
    lane.extruder_temp = 0
    lane.bed_temp = 0
    lane.runout_lane = None
    lane.status = "Loaded"
    lane.td1_data = {}
    lane._selector_state = None
    lane.get_toolhead_pre_sensor_state = MagicMock(return_value=False)
    lane.buffer_status = MagicMock(return_value=None)
    lane._set_gpio_pin = AFCCanvasLane._set_gpio_pin.__get__(lane, AFCCanvasLane)
    return lane


def _make_configured_canvas_lane(monkeypatch, **config_values):
    afc = MockAFC()
    afc.gcode.register_mux_command = MagicMock()
    printer = MockPrinter(afc=afc)
    printer._objects["drv8833 motor"] = MagicMock()
    pins = MagicMock()
    pins.setup_pin.side_effect = [MagicMock(), MagicMock()]
    printer._objects["pins"] = pins

    def mock_lane_init(lane, config):
        lane.printer = printer
        lane.afc = afc
        lane.logger = afc.logger
        lane.reactor = printer.get_reactor()
        lane.name = "lane1"
        lane.fullname = "AFC_canvas_lane lane1"
        lane.custom_load_cmd = config.get("custom_load_cmd", None)
        lane.custom_unload_cmd = config.get("custom_unload_cmd", None)

    monkeypatch.setattr(AFCLane, "__init__", mock_lane_init)
    values = {
        "drv8833": "motor",
        "odometer_pin": "PA0",
        "odometer_resolution": 0.5,
    }
    values.update(config_values)
    config = MockConfig(name="AFC_canvas_lane lane1", printer=printer, values=values)
    return AFCCanvasLane(config)


def _make_initialized_canvas_lane(
    monkeypatch: pytest.MonkeyPatch,
) -> AFCCanvasLane:
    lane = _make_configured_canvas_lane(monkeypatch)
    lane.afc.tool_cut = True
    lane.afc.park = True
    lane.afc.form_tip = False
    lane.afc.tool_cut_cmd = "AFC_CUT"
    lane.afc.park_cmd = "AFC_PARK"
    lane.afc.form_tip_cmd = "AFC"
    lane.afc._check_extruder_temp = MagicMock(return_value=False)
    lane.afc.move_e_pos = MagicMock()
    lane.unit_obj = MagicMock()
    lane.unit_obj.cutter_sensor_state = False
    lane.unit_obj.lane_unloading = MagicMock()
    lane.extruder_obj = MagicMock()
    lane.extruder_obj.name = "extruder"
    lane.extruder_obj.tool_stn_unload = 40.0
    lane.extruder_obj.tool_unload_speed = 20.0
    lane.hub_obj = None
    lane.loaded_to_hub = True
    lane.short_moves_speed = 20.0
    lane.select_lane = MagicMock()
    lane.disable_buffer = MagicMock()
    lane.disengage_motors = MagicMock()
    lane.get_toolhead_pre_sensor_state = MagicMock(return_value=False)
    return lane


def test_odometer_load_threshold_defaults_to_three(monkeypatch):
    lane = _make_configured_canvas_lane(monkeypatch)

    assert lane.odometer_load_threshold == 3


def test_odometer_load_threshold_is_configurable(monkeypatch):
    lane = _make_configured_canvas_lane(monkeypatch, odometer_load_threshold=7)

    assert lane.odometer_load_threshold == 7


def test_canvas_load_timeouts_have_expected_defaults(monkeypatch):
    lane = _make_configured_canvas_lane(monkeypatch)

    assert lane.load_to_toolhead_timeout == 30.0
    assert lane.extruder_feed_timeout == 10.0


def test_canvas_load_timeouts_are_configurable(monkeypatch):
    lane = _make_configured_canvas_lane(
        monkeypatch,
        load_to_toolhead_timeout=45.0,
        extruder_feed_timeout=15.0,
    )

    assert lane.load_to_toolhead_timeout == 45.0
    assert lane.extruder_feed_timeout == 15.0


def test_canvas_load_recovery_defaults(monkeypatch):
    lane = _make_configured_canvas_lane(monkeypatch)

    assert lane.load_attempts == 3
    assert lane.load_recovery_retract_distance == 30.0


def test_canvas_load_recovery_is_configurable(monkeypatch):
    lane = _make_configured_canvas_lane(
        monkeypatch,
        load_attempts=5,
        load_recovery_retract_distance=18.5,
    )

    assert lane.load_attempts == 5
    assert lane.load_recovery_retract_distance == 18.5


def test_move_translates_signed_direction():
    lane = _make_canvas_lane()

    gcmd = MagicMock()
    AFCCanvasLane.move(lane, -12.0, 30.0, 400.0, gcmd=gcmd)

    lane.unit_obj.select_lane.assert_called_once_with(lane, gcmd=gcmd)
    lane.canvas_motor.drv8833_move.assert_called_once_with(
        30.0, -12.0, wait_for_completion=True
    )


def test_canvas_feed_keeps_extruder_moving_until_canvas_completes():
    lane = _make_canvas_lane()
    lane.canvas_motor.active = True

    def move_e_side_effect(*args, **kwargs):
        if lane.afc.move_e_pos.call_count >= 3:
            lane.canvas_motor.active = False

    lane.afc.move_e_pos.side_effect = move_e_side_effect

    AFCCanvasLane._move_canvas_with_extruder_feed(
        lane, 12.0, 20.0, 25.0, "CANVAS tool load extra move", MagicMock()
    )

    lane.canvas_motor.drv8833_move.assert_called_once_with(
        20.0, 12.0, wait_for_completion=False
    )
    assert lane.afc.move_e_pos.call_args_list == [
        call(1.0, 25.0, "CANVAS tool load extra move", wait_tool=True),
        call(1.0, 25.0, "CANVAS tool load extra move", wait_tool=True),
        call(1.0, 25.0, "CANVAS tool load extra move", wait_tool=True),
    ]
    lane.canvas_motor.drv8833_set_speed.assert_called_once_with(0.0)


def test_do_enable_false_stops_motor():
    lane = _make_canvas_lane()

    lane.do_enable(False)

    lane.canvas_motor.drv8833_set_speed.assert_called_once_with(0.0)


def test_set_extruder_assist_applies_signed_offset():
    lane = _make_canvas_lane()

    AFCCanvasLane.set_extruder_assist(lane, -25.0, 5.0)

    lane.canvas_motor.drv8833_set_speed.assert_called_once_with(-20.0)


def test_move_to_without_homing_returns_success():
    lane = _make_canvas_lane()

    success, moved, warn = AFCCanvasLane.move_to(
        lane, 30.0, SpeedMode.LONG, use_homing=False, gcmd=MagicMock())

    assert success is True
    assert moved == 0
    assert warn == AFCMoveWarning.NONE
    lane.move_advanced.assert_called_once_with(30.0, SpeedMode.LONG, gcmd=ANY)


def test_move_to_with_homing_stops_on_sensor():
    lane = _make_canvas_lane()
    lane.get_toolhead_pre_sensor_state = MagicMock(side_effect=[False, True])
    lane.move = MagicMock()

    success, moved, warn = AFCCanvasLane.move_to(
        lane, 20.0, SpeedMode.SHORT, endstop=AFCHomingPoints.TOOL, use_homing=True,
        gcmd=MagicMock(),
    )

    assert success is True
    assert moved == 5.0
    assert warn == AFCMoveWarning.NONE


def test_odometer_counts_active_edges_only():
    lane = _make_canvas_lane()

    AFCCanvasLane.odometer_callback(lane, 1.0, True)
    AFCCanvasLane.odometer_callback(lane, 2.0, True)
    AFCCanvasLane.odometer_callback(lane, 3.0, False)
    AFCCanvasLane.odometer_callback(lane, 4.0, True)

    assert lane.odometer_count == 2
    assert lane.get_odometer_distance() == 1.0


def test_move_with_odometer_uses_set_speed_and_stops_at_target():
    lane = _make_canvas_lane()
    lane.reset_odometer = MagicMock()
    lane.unit_obj.select_lane = MagicMock()
    lane.get_odometer_distance = MagicMock(side_effect=[0.0, 0.5, 1.0, 1.5, 2.0])
    lane.reactor.monotonic = MagicMock(side_effect=[0.0, 0.0, 0.01, 0.01, 0.02, 0.02, 0.03])
    lane.reactor.pause = MagicMock()

    moved = AFCCanvasLane.move_with_odometer(lane, 2.0, 25.0, gcmd=MagicMock())

    assert moved == 2.0
    lane.reset_odometer.assert_called_once_with()
    lane.unit_obj.select_lane.assert_called_once_with(lane, gcmd=ANY)
    assert lane.canvas_motor.drv8833_set_speed.call_args_list[0] == call(25.0)
    assert lane.canvas_motor.drv8833_set_speed.call_args_list[-1] == call(0.0)


def test_move_with_odometer_stops_early_when_condition_is_met():
    lane = _make_canvas_lane()
    lane.reset_odometer = MagicMock()
    lane.unit_obj.select_lane = MagicMock()
    lane.get_odometer_distance = MagicMock(return_value=0.5)
    lane.reactor.monotonic = MagicMock(return_value=0.0)
    lane.reactor.pause = MagicMock()
    stop_condition = MagicMock(side_effect=[False, True])

    moved = AFCCanvasLane.move_with_odometer(
        lane, 3.0, 20.0, stop_condition=stop_condition, gcmd=MagicMock()
    )

    assert moved == 0.5
    assert lane.canvas_motor.drv8833_set_speed.call_args_list[0] == call(20.0)
    assert lane.canvas_motor.drv8833_set_speed.call_args_list[-1] == call(0.0)


class TestAFCCanvasLaneSetupLedPin:
    def test_missing_pin_is_not_configured(self, monkeypatch):
        lane = _make_configured_canvas_lane(monkeypatch)
        pins = lane.printer.lookup_object("pins")

        assert lane.red_led_pin is None
        assert lane.white_led_pin is None
        pins.setup_pin.assert_not_called()

    def test_pin_is_configured_for_software_pwm(self, monkeypatch):
        lane = _make_configured_canvas_lane(monkeypatch, led_red_pin="PA1")
        pins = lane.printer.lookup_object("pins")

        pins.setup_pin.assert_called_once_with("pwm", "PA1")
        lane.red_led_pin.setup_cycle_time.assert_called_once_with(0.01, False)
        lane.red_led_pin.setup_start_value.assert_called_once_with(0.0, 0.0)
        lane.red_led_pin.setup_max_duration.assert_called_once_with(0.0)
        assert lane.red_led_pin.last_set_time == 0.0
        assert lane.white_led_pin is None


class TestAFCCanvasLaneSetGpioPin:
    def test_missing_pin_returns_without_scheduling(self, monkeypatch):
        lane = _make_configured_canvas_lane(monkeypatch)
        lane.reactor.monotonic = MagicMock()

        lane._set_gpio_pin(None, 0.5)

        lane.reactor.monotonic.assert_not_called()

    def test_sets_fractional_pwm_at_mcu_schedule_time(self, monkeypatch):
        lane = _make_configured_canvas_lane(monkeypatch, led_red_pin="PA1")
        pin = lane.red_led_pin
        lane.reactor.monotonic = MagicMock(return_value=10.0)
        pin.get_mcu.return_value.estimated_print_time.return_value = 4.0
        pin.get_mcu.return_value.min_schedule_time.return_value = 0.05

        lane._set_gpio_pin(pin, 0.35)

        pin.set_pwm.assert_called_once()
        print_time, value = pin.set_pwm.call_args.args
        assert print_time == pytest.approx(4.15)
        assert value == 0.35
        assert pin.last_set_time == pytest.approx(4.15)

    def test_respects_previous_pin_schedule_time(self, monkeypatch):
        lane = _make_configured_canvas_lane(monkeypatch, led_red_pin="PA1")
        pin = lane.red_led_pin
        pin.last_set_time = 6.0
        pin.get_mcu.return_value.estimated_print_time.return_value = 4.0
        pin.get_mcu.return_value.min_schedule_time.return_value = 0.05

        lane._set_gpio_pin(pin, 0.75)

        pin.set_pwm.assert_called_once_with(6.2, 0.75)
        assert pin.last_set_time == 6.2


class TestAFCCanvasLaneDisengageMotors:
    @pytest.mark.parametrize("distance", [0.0, -1.0])
    def test_disabled_release_stops_without_moving(self, monkeypatch, distance):
        lane = _make_configured_canvas_lane(monkeypatch, disengage_distance=distance)
        lane.reactor.pause = MagicMock()

        lane.disengage_motors(1.0, MagicMock())

        lane.canvas_motor.drv8833_move.assert_not_called()
        lane.canvas_motor.drv8833_set_speed.assert_called_once_with(0.0)
        lane.reactor.pause.assert_not_called()

    @pytest.mark.parametrize(
        "direction, expected_distance", [(1.0, -2.0), (0.0, -2.0), (-1.0, 2.0)]
    )
    def test_completed_release_stops_in_both_directions(
        self, monkeypatch, direction, expected_distance
    ):
        lane = _make_configured_canvas_lane(monkeypatch, disengage_distance=2.0)
        lane.unit_obj = MagicMock()
        lane.short_moves_accel = 400.0
        lane.canvas_motor.active = True
        lane.reactor.monotonic = MagicMock(side_effect=[10.0, 10.5, 10.5])

        def complete_release(until):
            if until != 10.5:
                lane.canvas_motor.active = False

        lane.reactor.pause = MagicMock(side_effect=complete_release)

        gcmd = MagicMock()
        lane.disengage_motors(direction, gcmd)

        lane.unit_obj.select_lane.assert_called_once_with(lane, gcmd=gcmd)
        lane.canvas_motor.drv8833_move.assert_called_once_with(
            30.0, expected_distance, wait_for_completion=False
        )
        assert lane.reactor.pause.call_args_list == [call(10.5), call(10.51)]
        assert lane.canvas_motor.active is False
        lane.canvas_motor.drv8833_set_speed.assert_called_once_with(0.0)

    def test_already_completed_release_does_not_poll(self, monkeypatch):
        lane = _make_configured_canvas_lane(monkeypatch)
        lane.short_moves_accel = 400.0
        lane.move = MagicMock()
        lane.canvas_motor.active = False
        lane.reactor.pause = MagicMock()

        gcmd = MagicMock()
        lane.disengage_motors(1.0, gcmd)

        lane.move.assert_called_once_with(
            -1.0, 30.0, 400.0, False, wait_for_completion=False, gcmd=gcmd
        )
        lane.reactor.pause.assert_called_once_with(100.5)
        lane.canvas_motor.drv8833_set_speed.assert_called_once_with(0.0)

    def test_stalled_release_stops_at_five_second_deadline(self, monkeypatch):
        lane = _make_configured_canvas_lane(monkeypatch)
        lane.short_moves_accel = 400.0
        lane.move = MagicMock()
        lane.canvas_motor.active = True
        lane.reactor.monotonic = MagicMock(side_effect=[10.0, 10.5, 15.495, 15.5])
        lane.reactor.pause = MagicMock()

        def stop_motor(speed):
            lane.canvas_motor.active = False

        lane.canvas_motor.drv8833_set_speed.side_effect = stop_motor

        gcmd = MagicMock()
        lane.disengage_motors(1.0, gcmd)

        lane.move.assert_called_once_with(
            -1.0, 30.0, 400.0, False, wait_for_completion=False, gcmd=gcmd
        )
        assert lane.reactor.pause.call_args_list == [call(10.5), call(pytest.approx(15.505))]
        lane.canvas_motor.drv8833_set_speed.assert_called_once_with(0.0)
        assert lane.canvas_motor.active is False

    @pytest.mark.parametrize("failure", ["move", "poll"])
    def test_stops_motor_when_release_raises(self, monkeypatch, failure):
        lane = _make_configured_canvas_lane(monkeypatch)
        lane.short_moves_accel = 400.0
        lane.move = MagicMock()
        lane.canvas_motor.active = True
        lane.reactor.pause = MagicMock()
        if failure == "move":
            lane.move.side_effect = RuntimeError("release failed")
        else:
            lane.reactor.pause.side_effect = [None, RuntimeError("release failed")]

        with pytest.raises(RuntimeError, match="release failed"):
            lane.disengage_motors(1.0, MagicMock())

        lane.canvas_motor.drv8833_set_speed.assert_called_once_with(0.0)


class TestAFCCanvasLaneApplyCanvasLed:
    def test_maps_fractional_red_and_white_channels_to_pwm(self, monkeypatch):
        lane = _make_configured_canvas_lane(
            monkeypatch,
            led_red_pin="PA1",
            led_white_pin="PA2",
        )
        lane._set_gpio_pin = MagicMock()

        lane.apply_canvas_led("0.25,0,0,0.7")

        assert lane._set_gpio_pin.call_args_list == [
            call(lane.red_led_pin, 0.25),
            call(lane.white_led_pin, 0.7),
        ]

    def test_missing_white_channel_defaults_to_off(self, monkeypatch):
        lane = _make_configured_canvas_lane(
            monkeypatch,
            led_red_pin="PA1",
            led_white_pin="PA2",
        )
        lane._set_gpio_pin = MagicMock()

        lane.apply_canvas_led("0.4")

        assert lane._set_gpio_pin.call_args_list == [
            call(lane.red_led_pin, 0.4),
            call(lane.white_led_pin, 0.0),
        ]

    def test_channel_values_are_clamped_to_pwm_range(self, monkeypatch):
        lane = _make_configured_canvas_lane(
            monkeypatch,
            led_red_pin="PA1",
            led_white_pin="PA2",
        )
        lane._set_gpio_pin = MagicMock()

        lane.apply_canvas_led("1.5,0,0,-0.2")

        assert lane._set_gpio_pin.call_args_list == [
            call(lane.red_led_pin, 1.0),
            call(lane.white_led_pin, 0.0),
        ]


def _make_canvas_tool_lane(monkeypatch, sensor_states=None):
    lane = _make_initialized_canvas_lane(monkeypatch)
    lane.extruder_obj.tool_stn = 72.0
    lane.extruder_obj.tool_load_speed = 25.0
    lane.long_moves_speed = 80.0
    if sensor_states is not None:
        lane.get_toolhead_pre_sensor_state = MagicMock(side_effect=sensor_states)
    return lane


class TestAFCCanvasLaneCanvasToolLoad:
    def test_loads_after_sensor_triggers_and_feeds_extruder(self, monkeypatch):
        lane = _make_canvas_tool_lane(monkeypatch, sensor_states=[False, False, True])
        lane.loaded_to_hub = False

        def record_extruder_feed(distance, speed, label, wait_tool=True):
            lane.odometer_count = 4

        lane.afc.move_e_pos.side_effect = record_extruder_feed
        gcmd = MagicMock()

        result = lane.canvas_tool_load(gcmd)

        assert result == (True, "")

        assert lane.afc.gcode.run_script_from_command.call_args_list == [
            call("AFC_PARK EXTRUDER=extruder")
        ]
        assert lane.afc.move_e_pos.call_args_list == [
            call(72.0, 25.0, "CANVAS tool load", wait_tool=True)
        ]
        assert lane.canvas_motor.drv8833_set_speed.call_args_list == [
            call(20.0), call(0.0),
        ]
        lane.select_lane.assert_called_once_with(gcmd=gcmd)
        lane.disengage_motors.assert_called_once_with(1.0, gcmd)
        assert lane.odometer_count == 4
        assert lane.loaded_to_hub is True
        assert lane.logger.messages == [
            ("info", "Attempting CANVAS tool load for lane1, try 1/3")
        ]
        lane.afc.error.handle_lane_failure.assert_not_called()

    def test_stops_when_cutter_sensor_is_engaged(self, monkeypatch):
        lane = _make_canvas_tool_lane(monkeypatch)
        lane.unit_obj.cutter_sensor_state = True
        gcmd = MagicMock()

        result = lane.canvas_tool_load(gcmd)

        assert result == (False, "CANVAS tool load failed: cutter sensor is engaged.")

        lane.select_lane.assert_called_once_with(gcmd=gcmd)
        lane.get_toolhead_pre_sensor_state.assert_not_called()
        lane.afc.gcode.run_script_from_command.assert_not_called()
        lane.afc.move_e_pos.assert_not_called()
        lane.canvas_motor.drv8833_set_speed.assert_not_called()
        lane.afc.error.handle_lane_failure.assert_not_called()
        assert lane.logger.messages == []

    @pytest.mark.parametrize("unload_length, recovery_times_out", [
        (None, False), (0.0, False), (30.0, False), (30.0, True),
    ])
    def test_fails_after_all_attempts_when_extruder_never_grabs_filament(
        self, monkeypatch, unload_length, recovery_times_out
    ):
        lane = _make_canvas_tool_lane(
            monkeypatch, sensor_states=[False, True, False, True, False, True])
        lane.loaded_to_hub = False
        lane.move_with_odometer = MagicMock()
        if unload_length is not None:
            lane.hub_obj = MagicMock(afc_bowden_length=0.0, afc_unload_bowden_length=unload_length)
        if recovery_times_out:
            lane.move_with_odometer.side_effect = TimeoutError()
        gcmd = MagicMock()

        result = lane.canvas_tool_load(gcmd)

        assert result == (False, "CANVAS tool load failed after 3 attempts.")

        assert lane.afc.move_e_pos.call_args_list == [
            call(72.0, 25.0, "CANVAS tool load", wait_tool=True),
            call(-40.0, 20.0, "CANVAS tool unload", wait_tool=True),
        ] * 3
        assert lane.disengage_motors.call_args_list == [
            call(1.0, gcmd), call(-1.0, gcmd),
        ] * 3
        if unload_length:
            assert lane.move_with_odometer.call_args_list == [call(-30.0, 80.0, gcmd=gcmd)] * 3
        else:
            lane.move_with_odometer.assert_not_called()
        assert lane.loaded_to_hub is True
        assert lane.odometer_count == 0
        expected_messages = []
        for attempt in (1, 2, 3):
            expected_messages.extend([
                ("info", f"Attempting CANVAS tool load for lane1, try {attempt}/3"),
                ("warning", "Odometer count after load is 0, which may mean the filament "
                            "was not grabbed by the extruder. Attempting to unload."),
            ])
            if recovery_times_out:
                expected_messages.append(
                    ("warning", "CANVAS tool load recovery failed while retracting filament "
                                "to the hub using the odometer."))
        assert lane.logger.messages == expected_messages

    def test_skips_zero_extruder_distances(self, monkeypatch):
        lane = _make_canvas_tool_lane(monkeypatch, sensor_states=[False, True, True])
        lane.loaded_to_hub = False
        lane.extruder_obj.tool_stn = 0.0
        lane.extruder_obj.tool_stn_unload = 0.0
        gcmd = MagicMock()

        assert lane.canvas_tool_load(gcmd) == (True, "")

        lane.afc.move_e_pos.assert_not_called()
        assert lane.disengage_motors.call_args_list == [call(1.0, gcmd), call(-1.0, gcmd)]
        assert lane.loaded_to_hub is True
        assert lane.odometer_count == 0
        assert lane.logger.messages == [
            ("info", "Attempting CANVAS tool load for lane1, try 1/3"),
            ("warning", "Odometer count after load is 0, which may mean the filament "
                        "was not grabbed by the extruder. Attempting to unload."),
            ("info", "Attempting CANVAS tool load for lane1, try 2/3"),
        ]

    def test_load_succeeds_without_park_macro(self, monkeypatch):
        lane = _make_canvas_tool_lane(monkeypatch, sensor_states=[False, False, True])
        lane.afc.park = False
        lane.loaded_to_hub = False

        def record_extruder_feed(distance, speed, label, wait_tool=True):
            lane.odometer_count = 4

        lane.afc.move_e_pos.side_effect = record_extruder_feed
        gcmd = MagicMock()

        result = lane.canvas_tool_load(gcmd)

        assert result == (True, "")

        lane.afc.gcode.run_script_from_command.assert_not_called()
        assert lane.loaded_to_hub is True
        assert lane.odometer_count == 4
        assert lane.logger.messages == [("info", "Attempting CANVAS tool load for lane1, try 1/3")]

    def test_load_succeeds_immediately_when_sensor_already_triggered(self, monkeypatch):
        lane = _make_canvas_tool_lane(monkeypatch, sensor_states=[True])
        lane.loaded_to_hub = False
        gcmd = MagicMock()

        result = lane.canvas_tool_load(gcmd)

        assert result == (True, "")

        lane.canvas_motor.drv8833_set_speed.assert_not_called()
        lane.afc.move_e_pos.assert_not_called()
        lane.disengage_motors.assert_not_called()
        assert lane.loaded_to_hub is False
        assert lane.logger.messages == [
            ("info", "Attempting CANVAS tool load for lane1, try 1/3")
        ]

    def test_load_feeds_bowden_length_once_sensor_triggers(self, monkeypatch):
        lane = _make_canvas_tool_lane(monkeypatch, sensor_states=[False, False, True])
        lane.loaded_to_hub = False
        lane.hub_obj = MagicMock(afc_bowden_length=50.0, afc_unload_bowden_length=30.0)
        lane._move_canvas_with_extruder_feed = MagicMock()

        def record_extruder_feed(distance, speed, label, wait_tool=True):
            lane.odometer_count = 4

        lane.afc.move_e_pos.side_effect = record_extruder_feed
        gcmd = MagicMock()

        result = lane.canvas_tool_load(gcmd)

        assert result == (True, "")

        lane._move_canvas_with_extruder_feed.assert_called_once_with(
            50.0, 20.0, 25.0, "CANVAS tool load extra move", gcmd)
        assert lane.loaded_to_hub is True
        assert lane.odometer_count == 4
        assert lane.logger.messages == [("info", "Attempting CANVAS tool load for lane1, try 1/3")]

    @pytest.mark.parametrize("recovery_times_out", [False, True])
    def test_load_recovers_when_bowden_feed_times_out(self, monkeypatch, recovery_times_out):
        lane = _make_canvas_tool_lane(
            monkeypatch, sensor_states=[False, False, True, True])
        lane.loaded_to_hub = False
        lane.hub_obj = MagicMock(afc_bowden_length=50.0, afc_unload_bowden_length=30.0)
        lane._move_canvas_with_extruder_feed = MagicMock(side_effect=TimeoutError())
        lane.move_with_odometer = MagicMock()
        if recovery_times_out:
            lane.move_with_odometer.side_effect = TimeoutError()
        gcmd = MagicMock()

        result = lane.canvas_tool_load(gcmd)

        assert result == (True, "")

        lane.afc.move_e_pos.assert_called_once_with(
            -50.0, 25.0, "CANVAS tool load recovery retract", wait_tool=True)
        lane.move_with_odometer.assert_called_once_with(-30.0, 80.0, gcmd=gcmd)
        assert lane.disengage_motors.call_args_list == [call(1.0, gcmd)]
        assert lane.loaded_to_hub is True
        expected_messages = [
            ("info", "Attempting CANVAS tool load for lane1, try 1/3"),
            ("warning", "CANVAS tool load timed out while moving filament from the hub "
                        "to the extruder. Attempting recovery."),
        ]
        if recovery_times_out:
            expected_messages.append(
                ("warning", "CANVAS tool load recovery failed while retracting filament "
                            "to the hub using the odometer."))
        expected_messages.append(("info", "Attempting CANVAS tool load for lane1, try 2/3"))
        assert lane.logger.messages == expected_messages

    @pytest.mark.parametrize("recovery_times_out", [False, True])
    def test_load_recovers_when_hub_move_times_out(self, monkeypatch, recovery_times_out):
        lane = _make_canvas_tool_lane(monkeypatch)
        lane.loaded_to_hub = False
        lane.get_toolhead_pre_sensor_state = MagicMock(return_value=False)
        lane.reactor = MagicMock()
        lane.reactor.monotonic = MagicMock(
            side_effect=[0.0, 31.0, 31.0, 62.0, 62.0, 93.0])
        lane.move_with_odometer = MagicMock()
        if recovery_times_out:
            lane.move_with_odometer.side_effect = TimeoutError()
        gcmd = MagicMock()

        result = lane.canvas_tool_load(gcmd)

        assert result == (False, "CANVAS tool load failed after 3 attempts.")

        assert lane.move_with_odometer.call_args_list == [call(-30.0, 80.0, gcmd=gcmd)] * 3
        lane.afc.move_e_pos.assert_not_called()
        assert lane.loaded_to_hub is False
        expected_messages = []
        for attempt in (1, 2, 3):
            expected_messages.extend([
                ("info", f"Attempting CANVAS tool load for lane1, try {attempt}/3"),
                ("warning", "CANVAS tool load timed out while moving filament to the hub. "
                            "Attempting recovery."),
            ])
            if recovery_times_out:
                expected_messages.append(
                    ("warning", "CANVAS tool load recovery failed while retracting filament "
                                "to the hub using the odometer."))
        assert lane.logger.messages == expected_messages


class TestAFCCanvasLaneRunCutterMacro:
    def test_runs_configured_cutter(self, monkeypatch):
        lane = _make_initialized_canvas_lane(monkeypatch)

        lane._run_cutter_macro(MagicMock())

        lane.extruder_obj.estats.increase_cut_total.assert_called_once_with()
        assert lane.afc.gcode.run_script_from_command.call_args_list == [
            call("AFC_CUT EXTRUDER=extruder")
        ]
        assert lane.logger.messages == []

    def test_skips_cutter_when_disabled(self, monkeypatch):
        lane = _make_initialized_canvas_lane(monkeypatch)
        lane.afc.tool_cut = False

        lane._run_cutter_macro(MagicMock())

        lane.extruder_obj.estats.increase_cut_total.assert_not_called()
        lane.afc.gcode.run_script_from_command.assert_not_called()
        assert lane.logger.messages == []


class TestAFCCanvasLaneRunPostCutMacros:
    def test_parks_after_cut_and_runs_builtin_tip_form(self, monkeypatch):
        lane = _make_initialized_canvas_lane(monkeypatch)
        lane.afc.form_tip = True
        form_tip = MagicMock()
        lane.printer._objects["AFC_form_tip"] = form_tip

        lane._run_post_cut_macros(MagicMock())

        assert lane.afc.gcode.run_script_from_command.call_args_list == [
            call("AFC_PARK EXTRUDER=extruder"),
            call("AFC_PARK EXTRUDER=extruder"),
        ]
        form_tip.tip_form.assert_called_once_with()
        assert lane.logger.messages == []

    def test_runs_custom_tip_form_without_parking(self, monkeypatch):
        lane = _make_initialized_canvas_lane(monkeypatch)
        lane.afc.tool_cut = False
        lane.afc.park = False
        lane.afc.form_tip = True
        lane.afc.form_tip_cmd = "CUSTOM_FORM_TIP"

        lane._run_post_cut_macros(MagicMock())

        assert lane.afc.gcode.run_script_from_command.call_args_list == [
            call("CUSTOM_FORM_TIP")
        ]
        assert lane.logger.messages == []

    def test_skips_disabled_post_cut_macros(self, monkeypatch):
        lane = _make_initialized_canvas_lane(monkeypatch)
        lane.afc.park = False
        lane.afc.form_tip = False

        lane._run_post_cut_macros(MagicMock())

        lane.afc.gcode.run_script_from_command.assert_not_called()
        assert lane.logger.messages == []


class TestAFCCanvasLaneRunCutterSequence:
    def test_succeeds_without_cutting_when_cutter_is_disabled(self, monkeypatch):
        lane = _make_initialized_canvas_lane(monkeypatch)
        lane.afc.tool_cut = False
        lane._run_cutter_macro = MagicMock()

        result = lane.run_cutter_sequence(MagicMock())

        assert result is True
        lane._run_cutter_macro.assert_not_called()
        assert lane.logger.messages == []

    def test_polls_from_current_time_until_sensor_disengages(self, monkeypatch):
        lane = _make_initialized_canvas_lane(monkeypatch)
        lane._run_cutter_macro = MagicMock()
        lane._cutter_sensor_engaged = MagicMock(side_effect=[True, False])
        lane.reactor.monotonic = MagicMock(side_effect=[10.0, 10.25])
        lane.reactor.pause = MagicMock()

        gcmd = MagicMock()
        result = lane.run_cutter_sequence(gcmd)

        assert result is True
        lane._run_cutter_macro.assert_called_once_with(gcmd)
        lane.reactor.pause.assert_called_once_with(10.255)
        assert lane.logger.messages == [
            ("info", "Attempting cutting filament, try 1/3")
        ]

    def test_retries_after_timeout_then_succeeds(self, monkeypatch):
        lane = _make_initialized_canvas_lane(monkeypatch)
        lane.load_attempts = 2
        lane._run_cutter_macro = MagicMock()
        lane._cutter_sensor_engaged = MagicMock(side_effect=[True, False])
        lane.reactor.monotonic = MagicMock(side_effect=[20.0, 23.0, 24.0])
        lane.reactor.pause = MagicMock()

        result = lane.run_cutter_sequence(MagicMock())

        assert result is True
        assert lane._run_cutter_macro.call_count == 2
        lane.reactor.pause.assert_not_called()
        assert lane.logger.messages == [
            ("info", "Attempting cutting filament, try 1/2"),
            (
                "warning",
                "Cutter sensor did not disengage after cutting filament. "
                "Trying again.",
            ),
            ("info", "Attempting cutting filament, try 2/2"),
        ]

    def test_returns_false_after_all_attempts_time_out(self, monkeypatch):
        lane = _make_initialized_canvas_lane(monkeypatch)
        lane.load_attempts = 2
        lane._run_cutter_macro = MagicMock()
        lane._cutter_sensor_engaged = MagicMock(return_value=True)
        lane.reactor.monotonic = MagicMock(side_effect=[0.0, 3.0, 4.0, 7.0])
        lane.reactor.pause = MagicMock()

        result = lane.run_cutter_sequence(MagicMock())

        assert result is False
        assert lane._run_cutter_macro.call_count == 2
        lane.reactor.pause.assert_not_called()
        assert lane.logger.messages == [
            ("info", "Attempting cutting filament, try 1/2"),
            (
                "warning",
                "Cutter sensor did not disengage after cutting filament. "
                "Trying again.",
            ),
            ("info", "Attempting cutting filament, try 2/2"),
            (
                "warning",
                "Cutter sensor did not disengage after cutting filament. "
                "Trying again.",
            ),
        ]


class TestAFCCanvasLaneCanvasToolUnload:
    def test_runs_macros_then_retracts(self, monkeypatch):
        lane = _make_canvas_tool_lane(monkeypatch)
        gcmd = MagicMock()

        result = lane.canvas_tool_unload(gcmd)

        assert result == (True, "")

        assert lane.afc.gcode.run_script_from_command.call_args_list == [
            call("AFC_CUT EXTRUDER=extruder"),
            call("AFC_PARK EXTRUDER=extruder"),
        ]
        assert lane.afc.move_e_pos.call_args_list == [
            call(-40.0, 20.0, "CANVAS tool unload", wait_tool=True)
        ]
        lane.select_lane.assert_called_once_with(gcmd=gcmd)
        lane.disengage_motors.assert_called_once_with(-1.0, gcmd)
        assert lane.loaded_to_hub is False
        lane.unit_obj.lane_unloading.assert_called_once_with(lane, gcmd=gcmd)
        assert lane.logger.messages == [
            ("info", "Attempting cutting filament, try 1/3"),
            ("info", "Attempting CANVAS tool unload for lane1, try 1/3"),
        ]
        lane.afc.error.handle_lane_failure.assert_not_called()

    def test_stops_when_cutter_sensor_is_engaged(self, monkeypatch):
        lane = _make_canvas_tool_lane(monkeypatch)
        events = MagicMock()
        lane._pulse_before_unload = events.pulse
        lane._cutter_sensor_engaged = events.cutter
        events.cutter.return_value = True
        lane.run_cutter_sequence = MagicMock()
        gcmd = MagicMock()

        result = lane.canvas_tool_unload(gcmd)

        assert result == (False,
                          "CANVAS tool unload failed: cutter sensor is engaged before cutting.")

        lane.select_lane.assert_called_once_with(gcmd=gcmd)
        lane.disable_buffer.assert_called_once_with()
        lane.unit_obj.lane_unloading.assert_called_once_with(lane, gcmd=gcmd)
        assert events.mock_calls == [call.pulse(), call.cutter()]
        lane.run_cutter_sequence.assert_not_called()
        lane.afc.gcode.run_script_from_command.assert_not_called()
        lane.afc.move_e_pos.assert_not_called()
        assert lane.loaded_to_hub is True
        assert lane.logger.messages == []

    def test_stops_when_cutter_retries_fail(self, monkeypatch):
        lane = _make_canvas_tool_lane(monkeypatch)
        lane.run_cutter_sequence = MagicMock(return_value=False)
        lane._run_post_cut_macros = MagicMock()
        gcmd = MagicMock()

        result = lane.canvas_tool_unload(gcmd)

        assert result == (
            False, "CANVAS tool unload failed: cutter sensor did not disengage after cutting.",
        )

        lane.run_cutter_sequence.assert_called_once_with(gcmd)
        lane._run_post_cut_macros.assert_not_called()
        lane.afc.move_e_pos.assert_not_called()
        assert lane.loaded_to_hub is True
        assert lane.logger.messages == []

    @pytest.mark.parametrize("bowden_length", [0.0, 60.0])
    def test_hub_retract_without_extruder_retract(self, monkeypatch, bowden_length):
        lane = _make_canvas_tool_lane(monkeypatch)
        lane.extruder_obj.tool_stn_unload = 0.0
        lane.hub_obj = MagicMock(afc_unload_bowden_length=bowden_length)
        lane.move_with_odometer = MagicMock()
        gcmd = MagicMock()

        result = lane.canvas_tool_unload(gcmd)

        assert result == (True, "")

        lane.afc.move_e_pos.assert_not_called()
        if bowden_length:
            lane.move_with_odometer.assert_called_once_with(-60.0, 80.0, gcmd=gcmd)
        else:
            lane.move_with_odometer.assert_not_called()
        assert lane.loaded_to_hub is False
        assert lane.logger.messages == [
            ("info", "Attempting cutting filament, try 1/3"),
            ("info", "Attempting CANVAS tool unload for lane1, try 1/3"),
        ]

    def test_recovers_when_hub_retract_times_out(self, monkeypatch):
        lane = _make_canvas_tool_lane(monkeypatch)
        lane.hub_obj = MagicMock(afc_unload_bowden_length=60.0)
        lane.move_with_odometer = MagicMock(side_effect=TimeoutError("stalled"))
        lane.long_moves_speed = 80.0
        gcmd = MagicMock()

        result = lane.canvas_tool_unload(gcmd)

        assert result == (False, "CANVAS tool unload failed after 3 attempts.")

        assert lane.move_with_odometer.call_args_list == [
            call(-60.0, 80.0, gcmd=gcmd),
        ] * 3
        lane.disengage_motors.assert_not_called()
        assert lane.loaded_to_hub is True
        assert lane.logger.messages == [
            ("info", "Attempting cutting filament, try 1/3"),
            ("info", "Attempting CANVAS tool unload for lane1, try 1/3"),
            ("warning", "CANVAS tool unload failed during Canvas-unit retract: stalled."),
            ("info", "Attempting CANVAS tool unload for lane1, try 2/3"),
            ("warning", "CANVAS tool unload failed during Canvas-unit retract: stalled."),
            ("info", "Attempting CANVAS tool unload for lane1, try 3/3"),
            ("warning", "CANVAS tool unload failed during Canvas-unit retract: stalled."),
        ]

    def test_fails_after_all_attempts_when_toolhead_sensor_stays_triggered(self, monkeypatch):
        lane = _make_canvas_tool_lane(monkeypatch)
        lane.get_toolhead_pre_sensor_state = MagicMock(return_value=True)
        gcmd = MagicMock()

        result = lane.canvas_tool_unload(gcmd)

        assert result == (False, "CANVAS tool unload failed after 3 attempts.")

        assert lane.afc.move_e_pos.call_args_list == [
            call(-40.0, 20.0, "CANVAS tool unload", wait_tool=True)
        ] * 3
        lane.disengage_motors.assert_not_called()
        assert lane.loaded_to_hub is True
        assert lane.logger.messages == [
            ("info", "Attempting cutting filament, try 1/3"),
            ("info", "Attempting CANVAS tool unload for lane1, try 1/3"),
            ("warning", "CANVAS tool unload failed during check toolhead sensor: CANVAS "
                        "tool unload failed to clear the shared toolhead sensor after "
                        "extruder retract."),
            ("info", "Attempting CANVAS tool unload for lane1, try 2/3"),
            ("warning", "CANVAS tool unload failed during check toolhead sensor: CANVAS "
                        "tool unload failed to clear the shared toolhead sensor after "
                        "extruder retract."),
            ("info", "Attempting CANVAS tool unload for lane1, try 3/3"),
            ("warning", "CANVAS tool unload failed during check toolhead sensor: CANVAS "
                        "tool unload failed to clear the shared toolhead sensor after "
                        "extruder retract."),
        ]


class TestAFCCanvasLanePulseBeforeUnload:
    def test_runs_backwards_for_600ms_then_stops(self, monkeypatch):
        lane = _make_initialized_canvas_lane(monkeypatch)
        events = MagicMock()
        lane.canvas_motor = events.motor
        lane.reactor = events.reactor
        events.reactor.monotonic.return_value = 10.0

        lane._pulse_before_unload()

        assert events.mock_calls == [
            call.motor.drv8833_set_speed(-30.0),
            call.reactor.monotonic(),
            call.reactor.pause(10.6),
            call.motor.drv8833_set_speed(0.0),
        ]
        assert lane.logger.messages == []

    def test_stops_motor_when_pause_fails(self, monkeypatch):
        lane = _make_initialized_canvas_lane(monkeypatch)
        lane.reactor = MagicMock()
        lane.reactor.pause.side_effect = RuntimeError("pause failed")

        with pytest.raises(RuntimeError, match="pause failed"):
            lane._pulse_before_unload()

        assert lane.canvas_motor.drv8833_set_speed.call_args_list == [
            call(-30.0), call(0.0),
        ]
        assert lane.logger.messages == []

    def test_disabled_skips_motor_and_pause(self, monkeypatch):
        lane = _make_configured_canvas_lane(monkeypatch, pulse_before_unload=False)
        lane.reactor = MagicMock()

        lane._pulse_before_unload()

        assert lane.pulse_before_unload is False
        lane.canvas_motor.drv8833_set_speed.assert_not_called()
        assert lane.reactor.mock_calls == []
        assert lane.logger.messages == []


class TestAFCCanvasLaneInit:
    @pytest.mark.parametrize("load_cmd, unload_cmd", [
        (None, None), ("MY_LOAD", "MY_UNLOAD"),
    ])
    def test_keeps_configured_custom_commands_without_adding_canvas_commands(
        self, monkeypatch, load_cmd, unload_cmd
    ):
        lane = _make_configured_canvas_lane(
            monkeypatch, custom_load_cmd=load_cmd, custom_unload_cmd=unload_cmd)

        assert lane.custom_load_cmd == load_cmd
        assert lane.custom_unload_cmd == unload_cmd
        lane.afc.gcode.register_mux_command.assert_not_called()
        assert lane.logger.messages == []

    def test_pulse_before_unload_defaults_to_true(self, monkeypatch):
        lane = _make_configured_canvas_lane(monkeypatch)

        assert lane.pulse_before_unload is True
        assert lane.logger.messages == []

    @pytest.mark.parametrize("enabled", [True, False])
    def test_pulse_before_unload_is_configurable(self, monkeypatch, enabled):
        lane = _make_configured_canvas_lane(monkeypatch, pulse_before_unload=enabled)

        assert lane.pulse_before_unload is enabled
        assert lane.logger.messages == []
