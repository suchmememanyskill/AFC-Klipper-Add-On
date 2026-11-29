from __future__ import annotations

import traceback
from typing import TYPE_CHECKING

import configfile

from extras.AFC_respond import AFCprompt

if TYPE_CHECKING:
    from gcode import GCodeCommand

    from extras.AFC_canvas_lane import AFCCanvasLane
    from extras.AFC_extruder import AFCExtruder
    from extras.AFC_utils import AFCGcmd

CONFIG_ERROR = getattr(configfile, "error", Exception)

try:
    from extras.AFC_utils import ERROR_STR
except Exception:
    raise CONFIG_ERROR(
        "Error when trying to import AFC_utils.ERROR_STR\n{}".format(
            traceback.format_exc()
        )
    )

try:
    from extras.AFC_lane import (
        AFCMoveWarning,
        AFCLaneState,
        AssistActive,
        MoveDirection,
        SpeedMode,
        AFCHomingPoints,
        AFCLane,
    )
except Exception:
    raise CONFIG_ERROR(
        ERROR_STR.format(import_lib="AFC_lane", trace=traceback.format_exc())
    )

try:
    from extras.AFC_unit import afcUnit
except Exception:
    raise CONFIG_ERROR(
        ERROR_STR.format(import_lib="AFC_unit", trace=traceback.format_exc())
    )


class afcCanvas(afcUnit):

    CALIBRATION_UNSUPPORTED = "Canvas does not support calibration."

    def __init__(self, config):
        super().__init__(config)
        self.type = config.get("type", "canvas")
        self.prep_distance = config.getfloat("prep_distance", self.short_move_dis)
        self.prep_speed = config.getfloat("prep_speed", self.short_moves_speed)
        self.eject_distance = config.getfloat("eject_distance", self.short_move_dis, above=0)
        self.eject_speed = config.getfloat("eject_speed", self.long_moves_speed, above=0)
        self.cutter_sensor_pin = config.get(
            "cutter_sensor_pin", config.get("cutter_pin", None)
        )
        self.enable_9v = self._setup_output_pin(config, config.get("enable_9v_pin", None))
        self.enable_24v = self._setup_output_pin(config, config.get("enable_24v_pin", None))
        self.cutter_sensor_state = False

        buttons = self.printer.load_object(config, "buttons")
        if self.cutter_sensor_pin is not None:
            buttons.register_buttons(
                [self.cutter_sensor_pin], self.cutter_callback
            )

    def cmd_UNIT_CALIBRATION(self, gcmd: GCodeCommand) -> None:
        prompt = AFCprompt(gcmd, self.logger)
        prompt.create_custom_p(
            f"{self.name} Calibration", self.CALIBRATION_UNSUPPORTED,
            cancel=True,
        )

    def cmd_UNIT_LANE_CALIBRATION(self, gcmd: GCodeCommand) -> None:
        self.cmd_UNIT_CALIBRATION(gcmd)

    def cmd_UNIT_BOW_CALIBRATION(self, gcmd: GCodeCommand) -> None:
        self.cmd_UNIT_CALIBRATION(gcmd)

    def cmd_AFC_UNIT_TD_ONE_CALIBRATION(self, gcmd: GCodeCommand) -> None:
        self.cmd_UNIT_CALIBRATION(gcmd)

    def calibrate_lane(self, cur_lane: AFCLane, tol: float,
                       gcmd: GCodeCommand) -> tuple[bool, str, float]:
        return False, self.CALIBRATION_UNSUPPORTED, 0.0

    def calibrate_bowden(
        self, cur_lane: AFCLane, dis: float, tol: float, gcmd: AFCGcmd,
    ) -> tuple[bool, str, float]:
        return False, self.CALIBRATION_UNSUPPORTED, 0.0

    def calibrate_td1(
        self, cur_lane: AFCLane, dis: float, tol: float, gcmd: AFCGcmd,
    ) -> tuple[bool, str, float]:
        return False, self.CALIBRATION_UNSUPPORTED, 0.0

    def eject_lane(self, lane: AFCLane, gcmd: AFCGcmd):
        try:
            getattr(lane, "move_with_odometer")(
                -self.eject_distance,
                self.eject_speed,
                stop_condition=lambda: not bool(lane.prep_state),
                gcmd=gcmd,
            )
        except TimeoutError:
            self.logger.warning(f"eject_lane: {lane.name} timed out")

        getattr(lane, 'disengage_motors')(-1.0, gcmd)

    def handle_connect(self):
        super().handle_connect()
        self.logo = '<span class=success--text>CANVAS Ready</span>\n'
        self.logo_error = '<span class=error--text>CANVAS Not Ready</span>\n'

    def _setup_output_pin(self, config, pin_name):
        if pin_name is None:
            return None
        pins = self.printer.load_object(config, "pins")
        pin = pins.setup_pin("digital_out", pin_name)
        if hasattr(pin, "setup_start_value"):
            pin.setup_start_value(1.0, 1.0)
        return pin

    def prep_load(self, lane: AFCLane, gcmd: AFCGcmd):
        self.logger.debug(f"prep_load: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_loading)

        try:
            getattr(lane, "move_with_odometer")(
                self.prep_distance,
                self.prep_speed,
                stop_condition=lambda: not bool(lane.prep_state),
                gcmd=gcmd,
            )
        except TimeoutError:
            self.logger.warning(f"prep_load: {lane.name} timed out")


    def prep_post_load(self, lane: AFCLane, gcmd: AFCGcmd):
        lane._load_state = lane.prep_state
        self.logger.debug(f"prep_post_load: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_ready)
        getattr(lane, "disengage_motors")(1.0, gcmd)

    def move_to_hub(
        self,
        lane: AFCLane,
        dist: float,
        dir: MoveDirection,
        use_homing: bool=True,
        speed_mode: SpeedMode=SpeedMode.LONG,
        assist_active: AssistActive=AssistActive.DYNAMIC,
        *,
        gcmd: AFCGcmd,
    ) -> tuple[bool, float|int, AFCMoveWarning]:
        move_distance = abs(dist) * float(dir)
        if not use_homing:
            lane.move_advanced(move_distance, speed_mode, gcmd=gcmd)
            return True, 0, AFCMoveWarning.NONE

        speed_data = lane.get_speed_accel(speed_mode)
        speed = speed_data[0] if isinstance(speed_data, tuple) else speed_data
        sensor_active = bool(lane.get_toolhead_pre_sensor_state())
        target_state = True if move_distance >= 0 else False
        if sensor_active == target_state:
            return True, 0, AFCMoveWarning.NONE

        remaining = abs(dist)
        moved = 0.0
        chunk = max(getattr(lane, "short_move_dis", self.short_move_dis), 1.0)
        while remaining > 0:
            step = min(chunk, remaining)
            lane.move(step * float(dir), speed, lane.short_moves_accel, False, gcmd=gcmd)
            moved += step
            remaining -= step
            if bool(lane.get_toolhead_pre_sensor_state()) == target_state:
                return True, moved, AFCMoveWarning.NONE

        return False, moved, AFCMoveWarning.WARN

    def load_then_home(self, lane: AFCLane, distance: float, assist_active: AssistActive,
                       endstop: AFCHomingPoints, gcmd: AFCGcmd
                    ) -> tuple[bool, float|int, AFCMoveWarning]:
        speed_data = lane.get_speed_accel(SpeedMode.LONG)
        speed = speed_data[0] if isinstance(speed_data, tuple) else speed_data
        return getattr(lane, "_canvas_move_until")(endstop, distance, speed, gcmd)

    def unit_load_lane(self, cur_lane: AFCCanvasLane, cur_extruder: AFCExtruder,
                       load_to_gears: bool=False, *, gcmd: AFCGcmd) -> bool:
        """
        Check and record a CANVAS toolhead load or report its failure.

        :param cur_lane: Lane to load
        :param cur_extruder: Extruder the lane loads into
        :param load_to_gears: Gear-only loading is not supported by CANVAS
        :param gcmd: command context this load is running under
        :return bool: True on a verified load, False on failure
        """
        if load_to_gears:
            error_str = f"Lane {cur_lane.name}: canvas does not support gear-only loading."
            self.afc.error.AFC_error(error_str, pause=self.afc.function.in_print(), gcmd=gcmd)
            return False

        load_state_commands = (
            f"\nSet the lane as unloaded with:\nUNSET_LANE_LOADED LANE={cur_lane.name}"
            f"\nOr set the lane as loaded with:\nSET_LANE_LOADED LANE={cur_lane.name}"
        )
        if cur_lane.status == AFCLaneState.ERROR:
            message = f"Cannot load lane {cur_lane.name}: lane is in an error state."
            self.afc.error.AFC_error(message + load_state_commands, pause=False, gcmd=gcmd)
            return False

        self.logger.info(f"Running CANVAS load sequence for lane {cur_lane.name}")
        success, error_message = cur_lane.canvas_tool_load(gcmd)
        if not success:
            self.afc.error.handle_lane_failure(cur_lane, error_message, gcmd=gcmd)

        if (not success
            or cur_lane.status == AFCLaneState.ERROR):
            message = (f"CANVAS load sequence for lane {cur_lane.name} "
                       "left the lane in an error state.")
            self.logger.warning(message + load_state_commands)
            return False

        if not cur_lane.get_toolhead_pre_sensor_state():
            message = ("CANVAS load did not trigger pre extruder gear toolhead sensor, "
                       "CHECK FILAMENT PATH\n||=====||====||==>--||\nTRG   LOAD   HUB   TOOL")
            message += ("\nTo resolve set lane loaded with "
                        f"`SET_LANE_LOADED LANE={cur_lane.name}` macro.")
            message += ("\nManually move filament until filament is right before toolhead extruder "
                        "gears,\nthen load into extruder gears with extrude button in your gui of "
                        "choice until the color fully changes")
            if self.afc.function.in_print():
                message += "\nOnce filament is fully loaded click resume to continue printing"
            self.afc.error.handle_lane_failure(cur_lane, message, gcmd=gcmd)
            return False

        cur_lane.status = AFCLaneState.TOOL_LOADED
        self.afc.save_vars()
        return True

    def unit_unload_lane(self, cur_lane: AFCCanvasLane, cur_extruder: AFCExtruder, *,
                         gcmd: AFCGcmd) -> bool:
        """
        Unload a CANVAS lane and record success or report failure.

        :param cur_lane: Lane to unload
        :param cur_extruder: Extruder the lane is loaded into
        :param gcmd: command context this unload is running under
        :return bool: True on success, False on failure
        """
        self.logger.info(f"Running CANVAS unload sequence for lane {cur_lane.name}")
        cur_lane.status = AFCLaneState.TOOL_UNLOADING

        success, error_message = cur_lane.canvas_tool_unload(gcmd)
        if not success:
            self.afc.error.handle_lane_failure(cur_lane, error_message, gcmd=gcmd)

        if (not success
            or cur_lane.status == AFCLaneState.ERROR):
            return False

        if self.afc.post_unload_macro is not None:
            self.afc.run_script(self.afc.post_unload_macro, gcmd=gcmd)

        cur_lane.set_tool_unloaded(normal_toolchange=True, gcmd=gcmd)
        cur_lane.status = AFCLaneState.NONE
        self.afc.save_vars()
        return True

    def lane_not_ready(self, lane: AFCLane, gcmd: AFCGcmd) -> None:
        """
        Clear the CANVAS load state and turn off the empty lane's LEDs.

        :param lane: Lane to mark as empty
        :param gcmd: command context, unused since LEDs are set via pins directly
        """
        self.logger.debug(f"lane_not_ready: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_off)
        lane._load_state = False

    def lane_loaded(self, lane: AFCLane, force: bool=False, *, gcmd: AFCGcmd) -> None:
        self.logger.debug(f"lane_loaded: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_ready)

    def lane_unloaded(self, lane: AFCLane, gcmd: AFCGcmd) -> None:
        self.logger.debug(f"lane_unloaded: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_off)
        lane._load_state = False

    def lane_loading(self, lane: AFCLane, gcmd: AFCGcmd) -> None:
        self.logger.debug(f"lane_loading: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_loading)

    def lane_unloading(self, lane: AFCLane, gcmd: AFCGcmd) -> None:
        self.logger.debug(f"lane_unloading: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_unloading)

    def lane_tool_loaded(self, lane: AFCLane, gcmd: AFCGcmd) -> None:
        self.logger.debug(f"lane_tool_loaded: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_tool_loaded)
        lane.extruder_obj.set_status_led(self.afc.led_tool_loaded)

    def lane_tool_unloaded(self, lane: AFCLane, gcmd: AFCGcmd) -> None:
        self.logger.debug(f"lane_tool_unloaded: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_ready)
        lane.extruder_obj.set_status_led(self.afc.led_tool_unloaded)

    def lane_tool_loaded_idle(self, lane: AFCLane, gcmd: AFCGcmd) -> None:
        self.logger.debug(f"lane_tool_loaded_idle: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_tool_loaded_idle)
        lane.extruder_obj.set_status_led(self.afc.led_tool_loaded_idle)

    def lane_fault(self, lane: AFCLane, gcmd: AFCGcmd) -> None:
        self.logger.debug(f"lane_fault: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_fault)

    def lane_illuminate_spool(self, lane):
        self.logger.debug(f"lane_illuminate_spool: {lane.name}")
        getattr(lane, "apply_canvas_led")(self.afc.led_spool_illum)

    def cutter_callback(self, eventtime, state):
        self.cutter_sensor_state = bool(state)

    def _get_startup_prep_state(self, lane: AFCLane) -> bool:
        prep_state = bool(getattr(lane, "prep_state", False))
        if getattr(lane, "_afc_prep_done", False):
            return prep_state

        endstop = lane.endstops.get(AFCHomingPoints.PREP, {}).get("endstop", None)
        if endstop is None or not hasattr(endstop, "query_endstop"):
            return prep_state

        toolhead = self.printer.lookup_object("toolhead", None)
        if toolhead is None or not hasattr(toolhead, "get_last_move_time"):
            return prep_state

        try:
            return bool(endstop.query_endstop(toolhead.get_last_move_time()))
        except Exception:
            return prep_state

    def system_Test(
        self,
        cur_lane: AFCLane,
        delay: float,
        assignTcmd: bool,
        enable_movement: bool,
        gcmd: AFCGcmd,
    ) -> bool:
        """
        Restore CANVAS lane state and report its tool mappings during PREP.

        :param cur_lane: Lane to initialize from its prep sensor state
        :param delay: Requested startup delay, unused by CANVAS
        :param assignTcmd: Whether to assign tool macros before reporting mappings
        :param enable_movement: Requested movement checks, unused by CANVAS
        :param gcmd: command context, threaded through to LED and sync helpers
        :return type: True when the lane startup checks complete
        """
        # For now, ignore movement checks
        msg = ""
        succeeded = True
        prep_state = self._get_startup_prep_state(cur_lane)
        cur_lane.prep_state = prep_state
        cur_lane._load_state = prep_state

        if not prep_state:
            self.lane_unloaded(cur_lane, gcmd=gcmd)
            msg = "EMPTY READY FOR SPOOL"
        else:
            self.lane_loaded(cur_lane, gcmd=gcmd)
            msg = "FILAMENT PRESENT"

            if (cur_lane.tool_loaded
                and cur_lane.extruder_obj is not None
                and cur_lane.extruder_obj.lane_loaded == cur_lane.name):
                cur_lane.sync_to_extruder(gcmd=gcmd)
                if self.afc.current == cur_lane.name:
                    self.lane_tool_loaded(cur_lane, gcmd=gcmd)
                else:
                    self.lane_tool_loaded_idle(cur_lane, gcmd=gcmd)
                msg += " in ToolHead"

        if assignTcmd:
            self.afc.function.TcmdAssign(cur_lane)

        cur_lane.send_lane_data()
        cur_lane.do_enable(False)
        self.logger.info(f"{cur_lane.name} tool cmd: {cur_lane.map_to_string():3} {msg}")
        cur_lane.set_afc_prep_done()
        return succeeded



def load_config_prefix(config):
    return afcCanvas(config)
