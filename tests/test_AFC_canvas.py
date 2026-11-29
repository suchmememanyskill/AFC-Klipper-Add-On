from __future__ import annotations

from unittest.mock import ANY, MagicMock, call

import pytest

from extras.AFC_canvas import afcCanvas
from extras.AFC_canvas_lane import AFCCanvasLane
from extras.AFC_functions import afcFunction
from extras.AFC_lane import (
    AFCMoveWarning, MoveDirection, SpeedMode, AFCHomingPoints, AFCLaneState,
)
from extras.AFC_spool import AFCSpool
from tests.conftest import (
    MockAFC, MockConfig, MockGCodeCommand, MockLogger, MockPrinter, MockReactor,
)


def _make_canvas_unit(name="CANVAS_1"):
    unit = afcCanvas.__new__(afcCanvas)
    afc = MockAFC()
    afc.error.pause_resume = MagicMock()
    afc.function.is_printing = MagicMock(return_value=False)
    reactor = MockReactor()
    afc.reactor = reactor
    printer = MockPrinter(afc=afc)

    unit.printer = printer
    unit.afc = afc
    unit.function = afc.function
    unit.logger = MockLogger()
    unit.reactor = reactor
    unit.name = name
    unit.type = "canvas"
    unit.prep_distance = 15.0
    unit.prep_speed = 25.0
    unit.short_move_dis = 5.0
    unit.short_moves_speed = 25.0
    unit.short_moves_accel = 400.0
    unit.tool_load_sync_speed_offset = 4.0
    unit.tool_unload_sync_speed_offset = 6.0
    unit.tool_unload_lane_extra_distance = 7.0
    unit.tool_unload_lane_extra_speed = 12.0
    unit.cutter_sensor_state = False
    unit.enable_9v = None
    unit.enable_24v = None
    return unit


def _make_lane(sensor_states=None):
    lane = MagicMock()
    lane.prep_state = True
    lane.short_move_dis = 4.0
    lane.short_moves_speed = 20.0
    lane.short_moves_accel = 300.0
    lane.led_not_ready = "1,0,0,0"
    lane.led_ready = "0,1,0,0"
    lane.led_loading = "0,0,1,0"
    lane.led_unloading = "1,1,0,0"
    lane.led_tool_loaded = "0,0,1,0"
    lane.led_tool_loaded_idle = "0,0,0,1"
    lane.led_tool_unloaded = "1,0,0,0"
    lane.extruder_obj = MagicMock()
    lane.apply_canvas_led = MagicMock()
    lane.get_speed_accel = MagicMock(return_value=(30.0, 300.0))
    lane.move = MagicMock()
    if sensor_states is None:
        sensor_states = [False]
    lane.get_toolhead_pre_sensor_state = MagicMock(side_effect=sensor_states)
    return lane


def test_prep_load_uses_configured_distance_and_speed():
    unit = _make_canvas_unit()
    lane = _make_lane()
    lane.move_with_odometer = MagicMock()

    gcmd = MagicMock()
    unit.prep_load(lane, gcmd=gcmd)

    args, kwargs = lane.move_with_odometer.call_args
    assert args[:2] == (15.0, 25.0)
    assert callable(kwargs["stop_condition"])


def test_prep_post_load_stops_motor():
    unit = _make_canvas_unit()
    lane = _make_lane()
    lane.disengage_motors = MagicMock()

    gcmd = MagicMock()
    unit.prep_post_load(lane, gcmd=gcmd)

    lane.apply_canvas_led.assert_called_once_with(unit.afc.led_ready)
    lane.disengage_motors.assert_called_once_with(1.0, gcmd)
    assert lane._load_state is True


def test_led_callbacks_use_canvas_led_outputs():
    unit = _make_canvas_unit()
    lane = _make_lane()

    unit.lane_tool_loaded(lane, gcmd=MagicMock())
    unit.lane_tool_unloaded(lane, gcmd=MagicMock())

    lane.apply_canvas_led.assert_any_call(unit.afc.led_tool_loaded)
    lane.apply_canvas_led.assert_any_call(unit.afc.led_ready)
    lane.extruder_obj.set_status_led.assert_any_call(unit.afc.led_tool_loaded)
    lane.extruder_obj.set_status_led.assert_any_call(unit.afc.led_tool_unloaded)


def test_cutter_callback_updates_sensor_state():
    unit = _make_canvas_unit()

    unit.cutter_callback(10.0, True)
    assert unit.cutter_sensor_state is True

    unit.cutter_callback(11.0, False)
    assert unit.cutter_sensor_state is False


def test_lane_unloaded_turns_led_off_and_clears_load_state():
    unit = _make_canvas_unit()
    lane = _make_lane()
    lane._load_state = True

    unit.lane_unloaded(lane, gcmd=MagicMock())

    lane.apply_canvas_led.assert_called_once_with(unit.afc.led_off)
    assert lane._load_state is False


def test_move_to_hub_succeeds_when_sensor_triggers():
    unit = _make_canvas_unit()
    lane = _make_lane(sensor_states=[False, True])

    success, moved, warn = unit.move_to_hub(
        lane, 10.0, MoveDirection.POS, True, speed_mode=SpeedMode.LONG, gcmd=MagicMock()
    )

    assert success is True
    assert moved == 4.0
    assert warn == AFCMoveWarning.NONE


def test_move_to_hub_warns_when_sensor_never_triggers():
    unit = _make_canvas_unit()
    lane = _make_lane(sensor_states=[False, False, False])

    success, moved, warn = unit.move_to_hub(
        lane, 8.0, MoveDirection.POS, True, speed_mode=SpeedMode.LONG, gcmd=MagicMock()
    )

    assert success is False
    assert moved == 8.0
    assert warn == AFCMoveWarning.WARN


def test_system_test_seeds_load_state_from_pressed_prep_endstop():
    unit = _make_canvas_unit()
    lane = _make_lane()
    lane.prep_state = False
    lane._load_state = False
    lane._afc_prep_done = False
    lane.name = "lane1"
    lane.map = ["T0"]
    lane.map_to_string.return_value = "T0"
    lane.tool_loaded = False
    lane.send_lane_data = MagicMock()
    lane.do_enable = MagicMock()
    lane.set_afc_prep_done = MagicMock()
    lane.endstops = {
        AFCHomingPoints.PREP: {"endstop": MagicMock(query_endstop=MagicMock(return_value=True))}
    }

    unit.system_Test(lane, delay=0.0, assignTcmd=False, enable_movement=False, gcmd=MagicMock())

    assert lane.prep_state is True
    assert lane._load_state is True
    lane.apply_canvas_led.assert_called_with(unit.afc.led_ready)
    lane.set_afc_prep_done.assert_called_once_with()


def test_system_test_falls_back_to_callback_state_without_prep_endstop():
    unit = _make_canvas_unit()
    lane = _make_lane()
    lane.prep_state = False
    lane._load_state = True
    lane._afc_prep_done = False
    lane.name = "lane1"
    lane.map = ["T0"]
    lane.map_to_string.return_value = "T0"
    lane.tool_loaded = False
    lane.send_lane_data = MagicMock()
    lane.do_enable = MagicMock()
    lane.set_afc_prep_done = MagicMock()
    lane.endstops = {}

    unit.system_Test(lane, delay=0.0, assignTcmd=False, enable_movement=False, gcmd=MagicMock())

    assert lane.prep_state is False
    assert lane._load_state is False
    lane.apply_canvas_led.assert_called_with(unit.afc.led_off)


@pytest.fixture
def canvas_unit() -> afcCanvas:
    afc = MockAFC()
    printer = MockPrinter(afc=afc)
    config = MockConfig(name="AFC_canvas CANVAS_1", printer=printer)
    return afcCanvas(config)


@pytest.fixture
def canvas_system_objects(canvas_unit: afcCanvas) -> tuple[afcCanvas, AFCCanvasLane]:
    """
    Build a CANVAS lane with real initialization and mocked hardware dependencies.

    :param canvas_unit: CANVAS unit owning the lane
    :return type: CANVAS unit and lane for startup tests
    """
    printer = canvas_unit.printer
    printer.objects["AFC_canvas CANVAS_1"] = canvas_unit
    printer.objects["drv8833 motor"] = MagicMock()
    config = MockConfig(
        name="AFC_canvas_lane lane1",
        printer=printer,
        values={
            "unit": "CANVAS_1:1",
            "drv8833": "motor",
            "odometer_pin": "PA0",
            "odometer_resolution": 0.5,
            "map": ["T0"],
        },
    )
    config.fileconfig.add_section("AFC_canvas CANVAS_1")
    config.getsection = MagicMock(return_value=MockConfig(
        name="AFC_canvas CANVAS_1", printer=printer))
    lane = AFCCanvasLane(config)
    lane.extruder_obj = MagicMock()
    lane.extruder_obj.lane_loaded = lane.name
    lane.sync_to_extruder = MagicMock()
    lane.send_lane_data = MagicMock()
    canvas_unit.afc.lanes[lane.name] = lane
    canvas_unit.lanes[lane.name] = lane
    assert canvas_unit.logger.messages == []
    return canvas_unit, lane


class TestAFCCanvasLaneNotReady:
    @pytest.mark.parametrize("load_state", [True, False])
    def test_clears_load_state_and_turns_led_off(self, canvas_system_objects, load_state):
        unit, lane = canvas_system_objects
        lane._load_state = load_state
        lane.apply_canvas_led = MagicMock()

        unit.lane_not_ready(lane, gcmd=MagicMock())

        assert lane.raw_load_state is False
        lane.apply_canvas_led.assert_called_once_with(unit.afc.led_off)
        assert unit.logger.messages == [("debug", "lane_not_ready: lane1")]


class TestAFCCanvasPrepCallback:
    @pytest.mark.parametrize("defer_removal", [False, True])
    def test_removed_spool_can_be_reinserted(self, canvas_system_objects, defer_removal):
        unit, lane = canvas_system_objects
        lane.set_afc_prep_done()
        lane.prep_state = True
        lane._load_state = True
        lane.status = AFCLaneState.LOADED
        lane.loaded_to_hub = True
        lane.apply_canvas_led = MagicMock()
        lane.move_with_odometer = MagicMock()
        lane.disengage_motors = MagicMock()
        unit.afc.function.is_printing.return_value = False
        unit.afc.function.check_macro_present.return_value = False
        unit.afc.last_prep_activity_time = 0.0
        if defer_removal:
            unit.afc.last_prep_activity_time = 99.0
        lane.reactor.register_callback = MagicMock()

        lane.prep_callback(100.0, False)
        lane.handle_prep_runout(100.0, False)

        assert lane.prep_state is False
        if defer_removal:
            assert lane.prep_recheck_pending is True
            assert lane.raw_load_state is True
            lane.reactor.register_callback.assert_called_once_with(
                lane._recheck_prep_runout, 102.0,
            )
            lane._recheck_prep_runout(103.0)
        else:
            lane.reactor.register_callback.assert_not_called()
        assert lane.prep_recheck_pending is False
        assert lane.raw_load_state is False
        assert lane.tool_loaded is False
        assert lane.loaded_to_hub is False
        assert lane.status == AFCLaneState.NONE
        assert lane.td1_data == {}
        lane.apply_canvas_led.assert_called_once_with(unit.afc.led_off)
        assert unit.logger.messages == [("debug", "lane_not_ready: lane1")]

        lane.prep_callback(137.0, True)

        assert lane.prep_state is True
        assert lane.raw_load_state is True
        assert lane.status == AFCLaneState.LOADED
        assert lane.prep_active is False
        assert lane.last_prep_time == 137.0
        assert unit.afc.last_prep_activity_time == 137.0
        lane.move_with_odometer.assert_called_once_with(
            unit.prep_distance, unit.prep_speed, stop_condition=ANY, gcmd="callback",
        )
        lane.disengage_motors.assert_called_once_with(1.0, "callback")
        assert lane.apply_canvas_led.call_args_list == [
            call(unit.afc.led_off),
            call(unit.afc.led_loading),
            call(unit.afc.led_loading),
            call(unit.afc.led_ready),
            call(unit.afc.led_ready),
        ]
        unit.afc.error.AFC_error.assert_not_called()
        unit.afc.spool._set_values.assert_called_once_with(lane, gcmd="callback")
        assert unit.logger.messages == [
            ("debug", "lane_not_ready: lane1"),
            ("debug", "Prep: callback triggered lane1"),
            ("debug", "lane_loading: lane1"),
            ("debug", "prep_load: lane1"),
            ("debug", "Prep: Load Done-lane1"),
            ("debug", "prep_post_load: lane1"),
            ("debug", "lane_loaded: lane1"),
        ]


class TestAFCCanvasLaneLoaded:
    @pytest.mark.parametrize("kwargs", [{}, {"force": False}, {"force": True}])
    def test_always_reapplies_canvas_ready_led(self, canvas_system_objects, kwargs):
        unit, lane = canvas_system_objects
        unit.afc.led_ready = "0.25,0,0,0.75"
        lane.led_ready = "1,0,0,0"
        lane.current_led_state = "loaded"
        lane.apply_canvas_led = MagicMock()

        unit.lane_loaded(lane, gcmd=MagicMock(), **kwargs)
        unit.lane_loaded(lane, gcmd=MagicMock(), **kwargs)

        assert lane.apply_canvas_led.call_args_list == [
            call("0.25,0,0,0.75"),
            call("0.25,0,0,0.75"),
        ]
        unit.afc.function.afc_led.assert_not_called()
        assert unit.logger.messages == [
            ("debug", "lane_loaded: lane1"),
            ("debug", "lane_loaded: lane1"),
        ]


class TestAFCCanvasCmdSetColor:
    @pytest.mark.parametrize("color,expected", [
        ("FF0000", "#FF0000"),
        ("#12AB34", "#12AB34"),
    ])
    def test_loaded_canvas_lane_refreshes_led_and_saves(
        self, canvas_system_objects, color, expected,
    ):
        unit, lane = canvas_system_objects
        unit.afc.units[unit.name] = unit
        lane._load_state = True
        lane.hub_obj = None
        lane.multi_color = ["FFFFFF", "000000"]
        lane.apply_canvas_led = MagicMock()
        spool = AFCSpool(MockConfig(name="AFC_Spool", printer=unit.printer))
        spool.afc = unit.afc
        spool.handle_connect()
        gcmd = MockGCodeCommand(params={"LANE": lane.name, "COLOR": color})
        assert lane.load_state is True
        assert lane.unit_obj is unit

        spool.cmd_SET_COLOR(gcmd)

        assert lane.color == expected
        assert lane.multi_color == []
        lane.send_lane_data.assert_called_once_with()
        lane.apply_canvas_led.assert_called_once_with(unit.afc.led_ready)
        unit.afc.save_vars.assert_called_once_with()
        assert unit.logger.messages == [("debug", "lane_loaded: lane1")]


class TestAFCCanvasSystemTest:
    @pytest.mark.parametrize("mapping,expected_map", [
        (["T0"], "T0 "),
        (["T10", "T2"], "T2, T10"),
        ([], "NONE"),
        (["NONE"], "NONE"),
    ])
    def test_list_mappings_complete_prep(self, canvas_system_objects, mapping, expected_map):
        unit, lane = canvas_system_objects
        lane.map = mapping
        lane._load_state = True

        result = unit.system_Test(lane, 0.0, False, False, MagicMock())

        assert result is True
        assert lane.map == mapping
        assert lane.prep_state is False
        assert lane._load_state is False
        assert lane._afc_prep_done is True
        lane.send_lane_data.assert_called_once_with()
        lane.canvas_motor.drv8833_set_speed.assert_called_once_with(0.0)
        unit.function.TcmdAssign.assert_not_called()
        lane.sync_to_extruder.assert_not_called()
        assert unit.logger.messages == [
            ("debug", "lane_unloaded: lane1"),
            ("info", f"lane1 tool cmd: {expected_map} EMPTY READY FOR SPOOL"),
        ]

    @pytest.mark.parametrize("tool_loaded,has_extruder,loaded_lane", [
        (False, True, "lane1"),
        (True, False, "lane1"),
        (True, True, "lane2"),
    ])
    def test_unconfirmed_tool_load_keeps_lane_ready(
        self, canvas_system_objects, tool_loaded, has_extruder, loaded_lane,
    ):
        unit, lane = canvas_system_objects
        lane.prep_state = True
        lane.tool_loaded = tool_loaded
        if has_extruder:
            lane.extruder_obj.lane_loaded = loaded_lane
        else:
            lane.extruder_obj = None

        result = unit.system_Test(lane, 0.0, False, False, MagicMock())

        assert result is True
        assert lane.prep_state is True
        assert lane._load_state is True
        assert lane._afc_prep_done is True
        lane.sync_to_extruder.assert_not_called()
        lane.send_lane_data.assert_called_once_with()
        lane.canvas_motor.drv8833_set_speed.assert_called_once_with(0.0)
        assert unit.logger.messages == [
            ("debug", "lane_loaded: lane1"),
            ("info", "lane1 tool cmd: T0  FILAMENT PRESENT"),
        ]

    @pytest.mark.parametrize("current,callback,color", [
        ("lane1", "lane_tool_loaded", "led_tool_loaded"),
        ("lane2", "lane_tool_loaded_idle", "led_tool_loaded_idle"),
    ])
    def test_restores_loaded_toolhead_state(
        self, canvas_system_objects, current, callback, color,
    ):
        unit, lane = canvas_system_objects
        lane.prep_state = True
        lane.tool_loaded = True
        unit.afc.current = current

        result = unit.system_Test(lane, 0.0, False, True, MagicMock())

        assert result is True
        assert lane.prep_state is True
        assert lane._load_state is True
        assert lane._afc_prep_done is True
        assert lane.tool_loaded is True
        assert lane.sync_to_extruder.call_count == 1
        lane.extruder_obj.set_status_led.assert_called_once_with(getattr(unit.afc, color))
        lane.send_lane_data.assert_called_once_with()
        lane.canvas_motor.drv8833_set_speed.assert_called_once_with(0.0)
        assert unit.logger.messages == [
            ("debug", "lane_loaded: lane1"),
            ("debug", f"{callback}: lane1"),
            ("info", "lane1 tool cmd: T0  FILAMENT PRESENT in ToolHead"),
        ]

    def test_assigns_mapping_before_logging(self, canvas_system_objects):
        unit, lane = canvas_system_objects
        lane.map = []

        def assign_mapping(cur_lane: AFCCanvasLane) -> None:
            """
            Simulate assigning a tool macro during PREP.

            :param cur_lane: Lane receiving the tool mapping
            """
            cur_lane.map = ["T2"]
            cur_lane.current_map = "T2"

        unit.function.TcmdAssign.side_effect = assign_mapping

        result = unit.system_Test(lane, 0.0, True, False, MagicMock())

        assert result is True
        assert lane.map == ["T2"]
        assert lane.current_map == "T2"
        assert lane.prep_state is False
        assert lane._load_state is False
        assert lane._afc_prep_done is True
        unit.function.TcmdAssign.assert_called_once_with(lane)
        lane.send_lane_data.assert_called_once_with()
        lane.canvas_motor.drv8833_set_speed.assert_called_once_with(0.0)
        assert unit.logger.messages == [
            ("debug", "lane_unloaded: lane1"),
            ("info", "lane1 tool cmd: T2  EMPTY READY FOR SPOOL"),
        ]


@pytest.fixture
def unsupported_prompt_messages() -> list[tuple[str, str]]:
    return [
        ("raw", "// action:prompt_begin CANVAS_1 Calibration"),
        ("raw", "// action:prompt_text Canvas does not support calibration."),
        ("raw", "// action:prompt_footer_button Cancel|RESPOND TYPE=command MSG=action:prompt_end"
         "|warning"),
        ("raw", "// action:prompt_show"),
    ]


class TestAFCCanvasCmdUnitCalibration:
    @pytest.mark.parametrize("has_lanes", [False, True])
    def test_shows_unsupported_prompt(
        self, canvas_unit: afcCanvas, unsupported_prompt_messages: list[tuple[str, str]],
        has_lanes: bool,
    ) -> None:
        if has_lanes:
            canvas_unit.lanes["lane1"] = MagicMock()

        canvas_unit.cmd_UNIT_CALIBRATION(MagicMock())

        assert canvas_unit.logger.messages == unsupported_prompt_messages
        canvas_unit.afc.gcode.run_script_from_command.assert_not_called()

    @pytest.mark.parametrize("command", [
        "UNIT_CALIBRATION", "UNIT_LANE_CALIBRATION", "UNIT_BOW_CALIBRATION",
        "AFC_UNIT_TD_ONE_CALIBRATION",
    ])
    def test_registered_command_shows_unsupported_prompt(
        self, canvas_unit: afcCanvas, unsupported_prompt_messages: list[tuple[str, str]],
        command: str,
    ) -> None:
        canvas_unit.gcode.register_mux_command = MagicMock()
        canvas_unit.afc.td1_defined = True
        canvas_unit.handle_connect()
        canvas_unit.handle_moonraker_connect()
        assert canvas_unit.logo == '<span class=success--text>CANVAS Ready</span>\n'
        assert canvas_unit.logo_error == '<span class=error--text>CANVAS Not Ready</span>\n'
        assert canvas_unit.afc.units == {"CANVAS_1": canvas_unit}
        callbacks = {
            call.args[0]: call.args[3]
            for call in canvas_unit.gcode.register_mux_command.call_args_list
        }

        callbacks[command](MagicMock())

        assert canvas_unit.logger.messages == unsupported_prompt_messages
        canvas_unit.afc.gcode.run_script_from_command.assert_not_called()


class TestAFCCanvasCmdUnitLaneCalibration:
    def test_shows_unsupported_prompt(
        self, canvas_unit: afcCanvas, unsupported_prompt_messages: list[tuple[str, str]],
    ) -> None:
        canvas_unit.cmd_UNIT_LANE_CALIBRATION(MagicMock())

        assert canvas_unit.logger.messages == unsupported_prompt_messages
        canvas_unit.afc.gcode.run_script_from_command.assert_not_called()


class TestAFCCanvasCmdUnitBowCalibration:
    def test_shows_unsupported_prompt(
        self, canvas_unit: afcCanvas, unsupported_prompt_messages: list[tuple[str, str]],
    ) -> None:
        canvas_unit.cmd_UNIT_BOW_CALIBRATION(MagicMock())

        assert canvas_unit.logger.messages == unsupported_prompt_messages
        canvas_unit.afc.gcode.run_script_from_command.assert_not_called()


class TestAFCCanvasCmdAFCUnitTDOneCalibration:
    def test_shows_unsupported_prompt(
        self, canvas_unit: afcCanvas, unsupported_prompt_messages: list[tuple[str, str]],
    ) -> None:
        canvas_unit.cmd_AFC_UNIT_TD_ONE_CALIBRATION(MagicMock())

        assert canvas_unit.logger.messages == unsupported_prompt_messages
        canvas_unit.afc.gcode.run_script_from_command.assert_not_called()


class TestAFCCanvasCalibrateLane:
    def test_rejects_calibration_without_touching_lane(self, canvas_unit: afcCanvas) -> None:
        lane = MagicMock()

        result = canvas_unit.calibrate_lane(lane, 5.0, MagicMock())

        assert result == (False, "Canvas does not support calibration.", 0.0)
        assert lane.mock_calls == []
        assert canvas_unit.logger.messages == []
        canvas_unit.afc.gcode.run_script_from_command.assert_not_called()

    @pytest.mark.parametrize("direct_hub", [False, True])
    @pytest.mark.parametrize("lanes,unit", [("lane1", None), ("all", None), ("all", "CANVAS_1")])
    def test_shared_calibration_displays_failure_without_moving_filament(
        self, canvas_unit: afcCanvas, direct_hub: bool, lanes: str, unit: str | None,
    ) -> None:
        config = MockConfig(name="AFC_functions", printer=canvas_unit.printer)
        config.access_tracking = {}
        functions = afcFunction(config)
        functions.handle_connect()
        lane = MagicMock()
        lane.name = "lane1"
        lane.unit_obj = canvas_unit
        lane.extruder_obj.is_standalone.return_value = False
        lane.load_state = True
        lane.prep_state = True
        lane.is_direct_hub.return_value = direct_hub
        canvas_unit.lanes["lane1"] = lane
        canvas_unit.afc.lanes["lane1"] = lane
        canvas_unit.afc.units["CANVAS_1"] = canvas_unit

        gcmd = MagicMock()
        result = functions._lane_calibration(lanes, unit, 5.0, 25.0, gcmd)

        assert result == (False, [], [])
        assert canvas_unit.logger.messages == [
            ("info", "Starting AFC distance Calibrations"),
            ("raw", "// action:prompt_begin AFC Calibration Failed"),
            ("raw", "// action:prompt_text AFC Calibration Failed for lane1. "),
            ("raw", "// action:prompt_text Fail message: Canvas does not support calibration."),
            ("raw", "// action:prompt_footer_button Cancel|RESPOND TYPE=command "
             "MSG=action:prompt_end|warning"),
            ("raw", "// action:prompt_show"),
        ]
        canvas_unit.afc.error.AFC_error.assert_called_once_with(
            "Canvas does not support calibration.", False, gcmd=gcmd,
        )
        lane.move.assert_not_called()
        lane.move_advanced.assert_not_called()
        lane.move_with_odometer.assert_not_called()
        canvas_unit.afc.gcode.run_script_from_command.assert_not_called()


class TestAFCCanvasCalibrateBowden:
    def test_rejects_calibration_without_touching_lane(self, canvas_unit: afcCanvas) -> None:
        lane = MagicMock()

        result = canvas_unit.calibrate_bowden(lane, 25.0, 5.0, MagicMock())

        assert result == (False, "Canvas does not support calibration.", 0.0)
        assert lane.mock_calls == []
        assert canvas_unit.logger.messages == []
        canvas_unit.afc.gcode.run_script_from_command.assert_not_called()


class TestAFCCanvasCalibrateTD1:
    def test_rejects_calibration_without_touching_lane(self, canvas_unit: afcCanvas) -> None:
        lane = MagicMock()

        result = canvas_unit.calibrate_td1(lane, 25.0, 5.0, MagicMock())

        assert result == (False, "Canvas does not support calibration.", 0.0)
        assert lane.mock_calls == []
        assert canvas_unit.logger.messages == []
        canvas_unit.afc.gcode.run_script_from_command.assert_not_called()


class TestAFCCanvasUnitLoadLane:
    @pytest.fixture
    def recovery_commands(self):
        return ("\nSet the lane as unloaded with:\nUNSET_LANE_LOADED LANE=lane1"
                "\nOr set the lane as loaded with:\nSET_LANE_LOADED LANE=lane1")

    @pytest.mark.parametrize("printing", [False, True])
    def test_rejects_gear_only_loading(self, canvas_system_objects, printing):
        unit, lane = canvas_system_objects
        lane.status = AFCLaneState.LOADED
        lane.canvas_tool_load = MagicMock()
        unit.afc.function.in_print.return_value = printing
        gcmd = MagicMock()

        assert unit.unit_load_lane(lane, lane.extruder_obj, load_to_gears=True, gcmd=gcmd) is False

        unit.afc.error.AFC_error.assert_called_once_with(
            "Lane lane1: canvas does not support gear-only loading.", pause=printing, gcmd=gcmd)
        lane.canvas_tool_load.assert_not_called()
        unit.afc.save_vars.assert_not_called()
        assert lane.status == AFCLaneState.LOADED
        assert unit.logger.messages == []

    def test_rejects_lane_already_in_error(self, canvas_system_objects, recovery_commands):
        unit, lane = canvas_system_objects
        lane.status = AFCLaneState.ERROR
        lane.canvas_tool_load = MagicMock()
        gcmd = MagicMock()

        assert unit.unit_load_lane(lane, lane.extruder_obj, gcmd=gcmd) is False

        unit.afc.error.AFC_error.assert_called_once_with(
            "Cannot load lane lane1: lane is in an error state." + recovery_commands,
            pause=False, gcmd=gcmd)
        lane.canvas_tool_load.assert_not_called()
        unit.afc.save_vars.assert_not_called()
        assert lane.status == AFCLaneState.ERROR
        assert unit.logger.messages == []

    @pytest.mark.parametrize("success", [False, True])
    def test_lane_failure_shows_recovery_commands(
        self, canvas_system_objects, recovery_commands, success
    ):
        unit, lane = canvas_system_objects
        lane.status = AFCLaneState.TOOL_LOADING
        lane.get_toolhead_pre_sensor_state = MagicMock(return_value=True)
        lane.canvas_tool_load = MagicMock(return_value=(False, "CANVAS tool load failed."))
        gcmd = MagicMock()
        if success:
            def report_sensor_error(_gcmd):
                lane.status = AFCLaneState.ERROR
                return True, ""

            lane.canvas_tool_load.side_effect = report_sensor_error

        assert unit.unit_load_lane(lane, lane.extruder_obj, gcmd=gcmd) is False

        lane.canvas_tool_load.assert_called_once_with(gcmd)
        lane.get_toolhead_pre_sensor_state.assert_not_called()
        unit.afc.save_vars.assert_not_called()
        if success:
            assert lane.status == AFCLaneState.ERROR
            unit.afc.error.handle_lane_failure.assert_not_called()
        else:
            assert lane.status == AFCLaneState.TOOL_LOADING
            unit.afc.error.handle_lane_failure.assert_called_once_with(
                lane, "CANVAS tool load failed.", gcmd=gcmd)
        assert unit.logger.messages == [
            ("info", "Running CANVAS load sequence for lane lane1"),
            ("warning", "CANVAS load sequence for lane lane1 left the lane in an error state."
             + recovery_commands),
        ]

    @pytest.mark.parametrize("printing", [False, True])
    def test_rejects_load_when_sensor_clears(self, canvas_system_objects, printing):
        unit, lane = canvas_system_objects
        lane.status = AFCLaneState.TOOL_LOADING
        lane.canvas_tool_load = MagicMock(return_value=(True, ""))
        lane.get_toolhead_pre_sensor_state = MagicMock(return_value=False)
        unit.afc.function.in_print.return_value = printing
        unit.afc.error.handle_lane_failure.side_effect = (
            lambda failed_lane, *args, **kwargs: setattr(failed_lane, "status", AFCLaneState.ERROR))
        gcmd = MagicMock()

        assert unit.unit_load_lane(lane, lane.extruder_obj, gcmd=gcmd) is False

        message = (
            "CANVAS load did not trigger pre extruder gear toolhead sensor, CHECK FILAMENT PATH"
            "\n||=====||====||==>--||\nTRG   LOAD   HUB   TOOL"
            "\nTo resolve set lane loaded with `SET_LANE_LOADED LANE=lane1` macro."
            "\nManually move filament until filament is right before toolhead extruder gears,"
            "\nthen load into extruder gears with extrude button in your gui of choice"
            " until the color fully changes"
        )
        if printing:
            message += "\nOnce filament is fully loaded click resume to continue printing"
        unit.afc.error.handle_lane_failure.assert_called_once_with(lane, message, gcmd=gcmd)
        unit.afc.save_vars.assert_not_called()
        assert lane.status == AFCLaneState.ERROR
        assert unit.logger.messages == [("info", "Running CANVAS load sequence for lane lane1")]

    def test_records_verified_load(self, canvas_system_objects):
        unit, lane = canvas_system_objects
        lane.status = AFCLaneState.TOOL_LOADING
        lane.canvas_tool_load = MagicMock(return_value=(True, ""))
        lane.get_toolhead_pre_sensor_state = MagicMock(return_value=True)
        gcmd = MagicMock()

        assert unit.unit_load_lane(lane, lane.extruder_obj, gcmd=gcmd) is True

        lane.canvas_tool_load.assert_called_once_with(gcmd)
        lane.get_toolhead_pre_sensor_state.assert_called_once_with()
        unit.afc.save_vars.assert_called_once_with()
        unit.afc.error.handle_lane_failure.assert_not_called()
        assert lane.status == AFCLaneState.TOOL_LOADED
        assert unit.logger.messages == [("info", "Running CANVAS load sequence for lane lane1")]


class TestAFCCanvasUnitUnloadLane:
    @pytest.mark.parametrize("post_macro", [None, "MY_POST_MACRO"])
    def test_records_successful_unload(self, canvas_system_objects, post_macro):
        unit, lane = canvas_system_objects
        lane.status = AFCLaneState.TOOL_LOADED
        lane.canvas_tool_unload = MagicMock(return_value=(True, ""))
        unit.afc.post_unload_macro = post_macro
        events = MagicMock()
        unit.afc.run_script = events.run_script
        lane.set_tool_unloaded = events.set_tool_unloaded
        unit.afc.save_vars = events.save_vars
        gcmd = MagicMock()

        def unload(_gcmd):
            assert lane.status == AFCLaneState.TOOL_UNLOADING
            return True, ""

        lane.canvas_tool_unload.side_effect = unload

        assert unit.unit_unload_lane(lane, lane.extruder_obj, gcmd=gcmd) is True

        lane.canvas_tool_unload.assert_called_once_with(gcmd)
        expected_calls = [
            call.set_tool_unloaded(normal_toolchange=True, gcmd=gcmd), call.save_vars(),
        ]
        if post_macro:
            expected_calls.insert(0, call.run_script("MY_POST_MACRO", gcmd=gcmd))
        assert events.mock_calls == expected_calls
        unit.afc.error.handle_lane_failure.assert_not_called()
        assert lane.status == AFCLaneState.NONE
        assert unit.logger.messages == [("info", "Running CANVAS unload sequence for lane lane1")]

    @pytest.mark.parametrize("success", [False, True])
    def test_preserves_lane_state_on_failure(self, canvas_system_objects, success):
        unit, lane = canvas_system_objects
        lane.status = AFCLaneState.TOOL_LOADED
        lane.tool_loaded = True
        unit.afc.post_unload_macro = "MY_POST_MACRO"
        unit.afc.run_script = MagicMock()
        lane.set_tool_unloaded = MagicMock()
        lane.canvas_tool_unload = MagicMock(return_value=(False, "CANVAS tool unload failed."))
        gcmd = MagicMock()
        if success:
            def report_sensor_error(_gcmd):
                lane.status = AFCLaneState.ERROR
                return True, ""

            lane.canvas_tool_unload.side_effect = report_sensor_error

        assert unit.unit_unload_lane(lane, lane.extruder_obj, gcmd=gcmd) is False

        lane.canvas_tool_unload.assert_called_once_with(gcmd)
        lane.set_tool_unloaded.assert_not_called()
        unit.afc.run_script.assert_not_called()
        unit.afc.save_vars.assert_not_called()
        assert lane.tool_loaded is True
        if success:
            assert lane.status == AFCLaneState.ERROR
            unit.afc.error.handle_lane_failure.assert_not_called()
        else:
            assert lane.status == AFCLaneState.TOOL_UNLOADING
            unit.afc.error.handle_lane_failure.assert_called_once_with(
                lane, "CANVAS tool unload failed.", gcmd=gcmd)
        assert unit.logger.messages == [("info", "Running CANVAS unload sequence for lane lane1")]
