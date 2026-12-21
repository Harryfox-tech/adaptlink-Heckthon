"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/addons/environments/RoomEnvironment.js";
import { createConnectionModel, type ConnectionRole } from "./connection-model";

type ConnectionProps = {
  paused: boolean;
  color: string;
  turn: number;
  expanded: boolean;
  focus: ConnectionRole | null;
  onSelect: (role: ConnectionRole) => void;
  onAvailability: (available: boolean) => void;
};

export default function ConnectionScene(props: ConnectionProps) {
  const host = useRef<HTMLDivElement>(null);
  const live = useRef(props);
  live.current = props;
  const repaint = useRef<() => void>(() => {});
  const [ready, setReady] = useState(false);
  useEffect(() => { repaint.current(); }, [props.paused, props.color, props.turn, props.expanded, props.focus]);

  useEffect(() => {
    const mount = host.current;
    if (!mount) return;
    const canvas = document.createElement("canvas");
    // Check first: WebGL-disabled devices should receive the poster without noisy renderer errors.
    const context = canvas.getContext("webgl2", { alpha: true, antialias: true, powerPreference: "low-power" });
    if (!context) { live.current.onAvailability(false); return; }
    let renderer: THREE.WebGLRenderer;
    try { renderer = new THREE.WebGLRenderer({ canvas, context, alpha: true, antialias: true }); }
    catch { live.current.onAvailability(false); return; }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 1.5));
    renderer.setClearColor(0x0c0c0c, 0);
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = 1.15;
    mount.appendChild(canvas);
    canvas.setAttribute("aria-hidden", "true");
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(34, 1, 0.1, 40);
    camera.position.set(0, 0, 8.3);
    const room = new RoomEnvironment();
    const pmrem = new THREE.PMREMGenerator(renderer);
    const environment = pmrem.fromScene(room, 0.025);
    scene.environment = environment.texture;
    room.dispose(); pmrem.dispose();
    const key = new THREE.DirectionalLight(0xe4edff, 3.2);
    key.position.set(-3, 4, 5);
    const rim = new THREE.DirectionalLight(props.color, 4);
    rim.position.set(3, -1, 3);
    scene.add(key, rim, new THREE.HemisphereLight(0xccd9ff, 0x131927, 0.9));
    const model = createConnectionModel();
    scene.add(model.object);
    const raycaster = new THREE.Raycaster();
    const pointer = new THREE.Vector2();
    let frame = 0, visible = true, disposed = false, dragging = false, contextHealthy = true;
    let lastX = 0, downX = 0, downY = 0, moved = false, yaw = 0, lastTurn = props.turn;
    let targetX = 0, targetY = 0, currentX = 0, currentY = 0, openness = props.expanded ? 1 : 0;
    let previousTime = 0;

    const draw = (now: number) => {
      frame = 0;
      if (disposed || !visible || document.hidden || !contextHealthy) return;
      const p = live.current;
      const delta = previousTime ? Math.min((now - previousTime) / 1000, 0.05) : 0.016;
      previousTime = now;
      const blend = p.paused ? 1 : 1 - Math.exp(-delta * 9);
      if (lastTurn !== p.turn) { yaw = 0; lastTurn = p.turn; }
      currentX += (targetX - currentX) * blend;
      currentY += (targetY - currentY) * blend;
      openness += ((p.expanded ? 1 : 0) - openness) * blend;
      model.object.rotation.set(
        -0.16 + (p.paused ? 0 : currentY),
        0.16 + yaw + THREE.MathUtils.degToRad(p.turn) + (p.paused ? 0 : currentX),
        -0.19 + (p.paused ? 0 : Math.sin(now / 2400) * 0.025),
      );
      model.object.position.y = p.paused ? 0 : Math.sin(now / 1600) * 0.035;
      rim.color.set(p.color);
      model.pieces.forEach((piece, index) => {
        piece.position.copy(model.spread[index]).multiplyScalar(openness);
        const selected = !p.focus || piece.userData.role === p.focus;
        model.materials[index].envMapIntensity = selected ? 1.5 : 0.65;
        model.materials[index].emissive.set(selected && p.focus ? p.color : "#000000");
        model.materials[index].emissiveIntensity = p.focus && selected ? 0.12 : 0;
      });
      renderer.render(scene, camera);
      if (!p.paused) frame = requestAnimationFrame(draw);
    };
    const wake = () => {
      if (!disposed && !frame && visible && !document.hidden && contextHealthy) {
        previousTime = 0; frame = requestAnimationFrame(draw);
      }
    };
    repaint.current = wake;
    const resize = () => {
      const { width, height } = mount.getBoundingClientRect();
      renderer.setSize(Math.max(width, 1), Math.max(height, 1));
      camera.aspect = width / Math.max(height, 1);
      camera.updateProjectionMatrix(); wake();
    };
    const ro = new ResizeObserver(resize);
    ro.observe(mount); resize();
    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      if (visible) wake(); else { cancelAnimationFrame(frame); frame = 0; }
    }, { rootMargin: "60px" });
    io.observe(mount);
    const down = (event: PointerEvent) => {
      if (!event.isPrimary || event.button !== 0) return;
      dragging = true; moved = false; lastX = downX = event.clientX; downY = event.clientY;
      mount.setPointerCapture(event.pointerId);
    };
    const move = (event: PointerEvent) => {
      if (dragging) {
        moved ||= Math.hypot(event.clientX - downX, event.clientY - downY) > 5;
        yaw += (event.clientX - lastX) * 0.008; lastX = event.clientX;
      } else if (event.pointerType !== "touch") {
        const r = mount.getBoundingClientRect();
        targetX = (event.clientX - r.left - r.width / 2) / r.width * 0.24;
        targetY = (event.clientY - r.top - r.height / 2) / r.height * 0.16;
      }
      wake();
    };
    const up = (event: PointerEvent) => {
      if (dragging && !moved && event.type === "pointerup") {
        const r = mount.getBoundingClientRect();
        pointer.set((event.clientX - r.left) / r.width * 2 - 1, -(event.clientY - r.top) / r.height * 2 + 1);
        model.object.updateMatrixWorld();
        raycaster.setFromCamera(pointer, camera);
        const hit = raycaster.intersectObjects(model.pieces)[0];
        if (hit) live.current.onSelect(hit.object.userData.role as ConnectionRole);
      }
      dragging = false;
      if (mount.hasPointerCapture(event.pointerId)) mount.releasePointerCapture(event.pointerId);
      wake();
    };
    const leave = () => { targetX = 0; targetY = 0; wake(); };
    const visibility = () => {
      if (document.hidden) { cancelAnimationFrame(frame); frame = 0; } else wake();
    };
    const lost = (event: Event) => {
      event.preventDefault(); contextHealthy = false; cancelAnimationFrame(frame); frame = 0;
      setReady(false); live.current.onAvailability(false);
    };
    const restored = () => { contextHealthy = true; setReady(true); live.current.onAvailability(true); wake(); };
    mount.addEventListener("pointerdown", down); mount.addEventListener("pointermove", move);
    mount.addEventListener("pointerup", up); mount.addEventListener("pointercancel", up);
    mount.addEventListener("pointerleave", leave);
    document.addEventListener("visibilitychange", visibility);
    canvas.addEventListener("webglcontextlost", lost); canvas.addEventListener("webglcontextrestored", restored);
    setReady(true); live.current.onAvailability(true); wake();
    return () => {
      disposed = true; cancelAnimationFrame(frame); ro.disconnect(); io.disconnect();
      mount.removeEventListener("pointerdown", down); mount.removeEventListener("pointermove", move);
      mount.removeEventListener("pointerup", up); mount.removeEventListener("pointercancel", up);
      mount.removeEventListener("pointerleave", leave);
      document.removeEventListener("visibilitychange", visibility);
      canvas.removeEventListener("webglcontextlost", lost); canvas.removeEventListener("webglcontextrestored", restored);
      model.dispose(); environment.dispose(); renderer.dispose(); canvas.remove();
      repaint.current = () => {};
    };
  }, []);

  return <div ref={host} className="connection-render" data-ready={ready}
    role="img" aria-label={ready
      ? "银蓝色三段连接雕塑，象征学生、企业与高校。可拖动旋转，或使用旁边的控制按钮。"
      : "银蓝色三段连接雕塑的静态展示，象征学生、企业与高校。可使用下方身份按钮探索平台。"}>
    {!ready && <div className="connection-poster" aria-hidden="true">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img src="/images/home/connection-sculpture.webp" width="1400" height="1200" alt="" />
    </div>}
  </div>;
}
