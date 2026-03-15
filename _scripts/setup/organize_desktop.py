
import os, shutil

DESKTOP = "C:/Users/DiegoTorres/Desktop"

# Folders to create and what goes in them
structure = {

    # ── NEUROLINUX / PI / ARM SCRIPTS ──────────────────────────────
    "NeuroLinux/_scripts/deploy": [
        "push_both.py","push_all_fix.py","push_all_fixes.py","push_all_run_demo.py",
        "push_and_run.py","push_and_test.py","push_bitnet_v2.py","push_cosmos_dance.py",
        "push_final_status.py","push_fix_run.py","push_main_only.py","push_neurohub.py",
        "push_neurohub2.py","push_neurohub3.py","push_panel_v4.py","push_session8_final.py",
        "push_yolo.py","deploy_neurohub.py","deploy_finetuned_qwen35.py",
        "deploy_to_pi_now.ps1","deploy_to_pi_now.py",
        "_deploy_after_nis_restart.py","_deploy_built_ui.py","_deploy_cookoff.py",
        "_deploy_neurohub.py","_deploy_neurohub2.py","_deploy_neurohub3.py",
        "_deploy_nis_full.py",
    ],

    "NeuroLinux/_scripts/fix_patch": [
        "fix_arm_now.py","fix_bitnet_and_download.sh","fix_bitnet_config.py",
        "fix_bitnet_ternary.py","fix_camera2.py","fix_camera_final.py",
        "fix_cosmos_h100.py","fix_cosmos_http2.py","fix_cosmos_route.py",
        "fix_env_predict.py","fix_final.py","fix_grip_transit.py","fix_h100.py",
        "fix_nis_neurostore.py","fix_pi_services.py","fix_remaining_pages.py",
        "fix_telemetry_page.py","fix_venv.py","fix_yolo_deps.py",
        "emergency_fix_nis.py","final_cosmos_fix.py",
        "_fix_agent_orphan.py","_fix_h100_env.py","_fix_named_positions.py",
        "_fix_nis.py","_fix_pi_h100_ports.py","_fix_sysprompt.py",
        "_fix_wave_inspect.py","_patch_agent.py","_patch_chat2.py",
        "_patch_detect_tip.py","_patch_main_pi_full.py",
        "patch_dashboard_chunks.py","update_pi_docs.py",
    ],

    "NeuroLinux/_scripts/restart": [
        "restart_and_verify.py","restart_nis_pi.py","restart_nis_pi2.py",
        "restart_pi.py","restart_predict2.py","restart_via_systemctl.py",
        "_restart_nis.py","_restart_nis2.py","_restart_nis_ssh.py",
        "reboot_and_verify.py","hard_restart_demo.py",
    ],

    "NeuroLinux/_scripts/pi": [
        "pi_ssh.py","pi_setup.sh",
        "_pi_cam_fix.py","_pi_cam_probe.py","_pi_cam_test.py",
        "_pi_chat_patcher.py","_pi_fix.py","_pi_identity_patcher.py",
        "_pi_identity_patcher2.py","_pi_nis_debug.py","_pi_patcher_chat.py",
        "_pi_snap_check.py","_pi_swap_upgrade.py",
        "_run_identity_patch2.py","_run_pi_patcher_chat.py",
        "install_deps.py","install_numpy.py","install_pip_and_start.py",
        "install_yolo.py","remote_build_cam_v2.py","remote_build_libcamera.py",
        "remote_install_rpicam.py","remote_media_capture.py","remote_v4l2_capture.py",
    ],

    "NeuroLinux/_scripts/arm_servo": [
        "jog_arm.py","arm_dance.py","save_touch_poses.py","tune_pick.py",
        "auto_servo_finder.py","neurolinux-panel-v4.1.py","panel_part2.py",
        "_auto_calibrate.py","_pick_align.py","_pick_final_test.py",
        "_pick_verify.py","_getpos_ssh.py","_install_and_getpos.py",
        "_read_servos_ssh.py","_sweep_left.py","_s1_sweep_quick.py",
        "_write_coms.py","_read_coms.py","_read_coms_full.py",
    ],

    # ── CALIBRATION ─────────────────────────────────────────────────
    "NeuroLinux/_calibration": [
        "calibrate_arm.py","calibrate_live.py","calibrate_poses.py",
        "calibrate_with_cosmos.py","perfect_calibration.py",
        "prop_calibrate.py","touch_calibrate.py","recal_timed.py",
        "solve_handeye.py","check_cal.py","check_nis_cal.py",
        "_r2_home_calibrate.py","_recal_interactive.py","_final_cal.py",
        "calibration.json","calibration_gains.json",
        "calib_photos","calibration_viz","hand_eye_data",
    ],

    # ── H100 SCRIPTS ────────────────────────────────────────────────
    "H100_Work/scripts": [
        "h100_cleanup.py","h100_cleanup_remote.sh","h100_gdino_server.py",
        "h100_launch.sh","h100_launch_lora.sh","h100_monitor.py",
        "h100_relaunch_jobs.sh","h100_restart_r2.sh","h100_snapshot.py",
        "h100_status.py","monitor_h100.py","backup_h100.py",
        "stress_h100.py","stress_h100_max.py","audit_h100_clean.py",
        "_fix_h100_env.py","_launch_all_gpus.py","_launch_nis.py",
        "_set_h100_env.py","_test_h100.py","fix_h100.py",
        "probe_h100_full.py","probe_h100_routes.py","probe_h100_schemas.py",
        "qwen_proxy.py","relay_h100.py","gpu7_bitnet_edge_v2.py",
        "dl_bitnet_full.py","deploy_finetuned_qwen35.py",
        "launch_nis_h100.sh","restore_new_h100.sh",
        "_vla_server.py","train_lighter_yolo.py","train_qwen35_lora.py",
        "train_reason2_sft.py","collect_finetune_data.py",
        "finetune_data.jsonl","finetune_data_stats.json",
        "h100_backup_tmp","h100_jobs","triton_models",
    ],

    "H100_Work/tunnel": [
        "start_tunnel_now.py","keep_tunnel.py","_setup_tunnel_autostart.ps1",
    ],

    "H100_Work/training": [
        "predict2_live.py","deep_cosmos_test.py","r2_accuracy_test.py",
        "debug_cosmos.py","test_cosmos_pipeline.py","upgrade_scene2.py",
        "read_scene2.py","_capture_programmed.py","_check_cam_exposure.py",
        "full_system_check.py",
    ],

    # ── COOKOFF / DEMO ───────────────────────────────────────────────
    "Cookoff_Demo": [
        "cookoff_day.py","cookoff_demo.py","run_cookoff.py","run_demo_now.py",
        "run_physical_demo.py","run_calibrated_demo.py","fast_demo.py",
        "demo_runner.py","record_cookoff_video.py","record_demo.py",
        "watch_and_demo.py","check_demo_result.py","check_cookoff.py",
        "test_demo_run_full.py","test_demo_run_v2.py","test_pipeline_v2.py",
        "test_upgraded_pipeline.py","time_breakdown.py",
        "push_cosmos_dance.py","recover_all.py","pull_pi_cosmos_page.py",
        "_snap_run_playback.py","_snap_inspect.py",
        "demo_log.txt","demo_before.jpg","demo_after.jpg",
        "demo_pick.jpg","demo_place.jpg","demo_warmed.jpg",
        "cookoff_demo_output","img_chunks",
    ],

    # ── DEBUG / CHECK / AUDIT ────────────────────────────────────────
    "NeuroLinux/_scripts/debug": [
        "check_endpoints.py","check_llm2.py","check_neurohub_status.py",
        "check_nis_logs.py","check_nis_version.py","check_pi_positions.py",
        "check_pipeline.py","check_ports.py","check_post_reboot.py",
        "check_routes.py","check_routes2.py","check_yolo_live.py",
        "diagnose_all.py","diag_pi.py","debug_match.py",
        "audit_pi.py","audit_positions.py",
        "verify_nis_pi.py","verify_pi_v3.py","verify_scene.py",
        "verify_bitnet.py","probe_live_endpoints.py",
        "probe_predict2_format.py","read_agent_endpoints.py",
        "read_hw_check.py","_read_chatrequest.py","_read_main_chat.py",
        "_diagnose_nis.py","_check_cam_exposure.py","_check_named_handler.py",
        "_check_nis_crash.py","_check_pi_files.py","_check_serial.py",
        "_check_ui.py","_debug_chat_path.py","_debug_chat_path2.py",
        "_debug_live_chat.py","_audit_dashboard.py","_audit_yolo_pi.py",
        "_verify_dashboard.py","_verify_fixes.py","_verify_pi.py",
        "_verify_poses_slow.py","_pi_nis_debug.py",
        "snap_debug.py","_yolo_snap.jpg",
        "ssh_debug.txt","ssh_err.txt",
        "find_ws_handler.py","test_cam_internal.py","test_h100.py",
        "test_microphone.py","test_p2_schema.py","test_ws_hybrid.py",
        "cam_test.py","pi_snapshot.jpg","pi_cam.jpg","table_snap.jpg",
        "__old_debug_scripts","__pycache__",
        "barrier_server.log","barrier_server_err.log",
    ],

    "NeuroLinux/_scripts/setup": [
        "create_github_repo.py","rebuild_neurohub2.py",
        "_find_neurohub2.py","_find_neurohub3.py",
        "_pi_identity_patcher.py","_pi_identity_patcher2.py",
        "quick_start.bat","_start_nis_via_agent.py",
        "deploy_to_pi_now.ps1","vscode_setup.md","free_ide_alternatives.md",
        "fix_microphone.md","neurohub-ui.tar.gz","pi_setup.sh",
    ],

    # ── AWS / INFRA BACKUPS ──────────────────────────────────────────
    "AWS_Backups": [
        "aws_alb_backup_20260305.json","aws_msk_backup_20260305.json",
        "brev_response_email.txt",
    ],

    # ── VISION / YOLO ────────────────────────────────────────────────
    "NeuroLinux/_scripts/vision": [
        "check_yolo_live.py","push_yolo.py","install_yolo.py",
        "_audit_yolo_pi.py","_yolo_snap.jpg","_check_cam_exposure.py",
        "_pi_cam_fix.py","_pi_cam_probe.py","_pi_cam_test.py",
        "capture_left_right.py","remote_media_capture.py","remote_v4l2_capture.py",
    ],
}

# Track moved files to avoid double moves
moved = set()
errors = []
count = 0

for folder, files in structure.items():
    dest_folder = os.path.join(DESKTOP, folder)
    os.makedirs(dest_folder, exist_ok=True)
    for fname in files:
        if fname in moved:
            continue
        src = os.path.join(DESKTOP, fname)
        if os.path.exists(src):
            dst = os.path.join(dest_folder, fname)
            try:
                shutil.move(src, dst)
                moved.add(fname)
                count += 1
                print(f"  MOVED  {fname} -> {folder}/")
            except Exception as e:
                errors.append(f"  ERROR  {fname}: {e}")
        # else silently skip (file may belong to multiple categories - first wins)

print(f"\n{'='*50}")
print(f"Moved {count} items")
if errors:
    print(f"\nErrors ({len(errors)}):")
    for e in errors:
        print(e)

# Show what's still on desktop
print(f"\nRemaining on desktop:")
for f in sorted(os.listdir(DESKTOP)):
    if f not in ('desktop.ini', 'organize_desktop.py', 'NUL'):
        ftype = "[DIR]" if os.path.isdir(os.path.join(DESKTOP, f)) else "[FILE]"
        print(f"  {ftype} {f}")
