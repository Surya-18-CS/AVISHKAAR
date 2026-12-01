import React, { useEffect, useRef } from "react";

const PARTICLE_COLORS = ["92, 232, 247", "231, 103, 255", "178, 255, 104"];

export function MicroscopicBackground() {
  const canvasRef = useRef(null);

  useEffect(() => {
    const canvas = canvasRef.current;
    const context = canvas?.getContext("2d");
    if (!canvas || !context) return undefined;

    const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const pointer = { x: 0, y: 0, targetX: 0, targetY: 0 };
    const particles = [];
    let width = 0;
    let height = 0;
    let rotation = 0;
    let frameId = 0;
    let lastFrame = 0;

    const createParticles = () => {
      particles.length = 0;
      const count = width < 700 ? 52 : 108;
      const clusterX = width * 0.7;
      const clusterWidth = Math.min(width * 0.65, 560);
      const clusterHeight = Math.min(height * 0.9, 760);

      for (let i = 0; i < count; i += 1) {
        const clustered = Math.random() < 0.72;
        particles.push({
          x: clustered ? clusterX + (Math.random() - 0.5) * clusterWidth : Math.random() * width,
          y: clustered ? height * 0.5 + (Math.random() - 0.5) * clusterHeight : Math.random() * height,
          vx: (Math.random() - 0.5) * 5,
          vy: (Math.random() - 0.5) * 5,
          radius: 0.6 + Math.random() * 1.5,
          alpha: 0.24 + Math.random() * 0.5,
          color: PARTICLE_COLORS[Math.floor(Math.random() * PARTICLE_COLORS.length)],
        });
      }
    };

    const resize = () => {
      width = window.innerWidth;
      height = window.innerHeight;
      const pixelRatio = Math.min(window.devicePixelRatio || 1, 1.35);
      canvas.width = Math.round(width * pixelRatio);
      canvas.height = Math.round(height * pixelRatio);
      context.setTransform(pixelRatio, 0, 0, pixelRatio, 0, 0);
      createParticles();
      draw(0, 0);
    };

    const drawHelix = (time, offsetX, offsetY) => {
      const centerX = width * 0.7 + offsetX;
      const centerY = height * 0.51 + offsetY;
      const radius = Math.min(width * 0.18, 142);
      const helixHeight = Math.min(height * 0.8, 820);
      const segments = 96;
      const points = [];

      context.save();
      context.globalCompositeOperation = "lighter";
      context.lineWidth = 2.8;
      context.shadowBlur = 18;

      for (let i = 0; i <= segments; i += 1) {
        const progress = i / segments;
        const angle = progress * Math.PI * 8 + rotation;
        const depth = Math.sin(angle);
        const first = {
          x: centerX + Math.cos(angle) * radius,
          y: centerY + (progress - 0.5) * helixHeight,
          depth,
        };
        const second = {
          x: centerX - Math.cos(angle) * radius,
          y: first.y,
          depth: -depth,
        };
        points.push([first, second]);

        if (i > 0) {
          const previous = points[i - 1];
          const glow = 0.44 + 0.42 * ((depth + 1) / 2);
          context.strokeStyle = `rgba(92, 232, 247, ${glow})`;
          context.shadowColor = "#5ce8f7";
          context.beginPath();
          context.moveTo(previous[0].x, previous[0].y);
          context.lineTo(first.x, first.y);
          context.stroke();

          context.strokeStyle = `rgba(231, 103, 255, ${glow * 0.88})`;
          context.shadowColor = "#e767ff";
          context.beginPath();
          context.moveTo(previous[1].x, previous[1].y);
          context.lineTo(second.x, second.y);
          context.stroke();
        }

        if (i % 6 === 0) {
          const pulse = 0.45 + 0.3 * (0.5 + 0.5 * Math.sin(time * 0.001 + i * 0.13));
          context.shadowBlur = 8;
          context.shadowColor = "#b2ff68";
          context.strokeStyle = `rgba(178, 255, 104, ${pulse})`;
          context.lineWidth = 1.6;
          context.beginPath();
          context.moveTo(first.x, first.y);
          context.lineTo(second.x, second.y);
          context.stroke();
          context.lineWidth = 2.8;
          context.shadowBlur = 18;
        }
      }

      context.restore();
    };

    const draw = (time, delta) => {
      pointer.x += (pointer.targetX - pointer.x) * 0.035;
      pointer.y += (pointer.targetY - pointer.y) * 0.035;
      if (!reducedMotion) rotation += delta * 0.085;

      context.globalCompositeOperation = "source-over";
      context.fillStyle = "#050912";
      context.fillRect(0, 0, width, height);

      const glow = context.createRadialGradient(
        width * 0.7 + pointer.x,
        height * 0.48 + pointer.y,
        0,
        width * 0.7 + pointer.x,
        height * 0.48 + pointer.y,
        Math.max(width, height) * 0.72,
      );
      glow.addColorStop(0, "rgba(12, 47, 62, 0.58)");
      glow.addColorStop(0.48, "rgba(20, 17, 44, 0.28)");
      glow.addColorStop(1, "rgba(5, 9, 18, 0)");
      context.fillStyle = glow;
      context.fillRect(0, 0, width, height);

      if (!reducedMotion) {
        for (const particle of particles) {
          particle.vx = Math.max(-9, Math.min(9, particle.vx + (Math.random() - 0.5) * 16 * delta));
          particle.vy = Math.max(-9, Math.min(9, particle.vy + (Math.random() - 0.5) * 16 * delta));
          particle.x += particle.vx * delta;
          particle.y += particle.vy * delta;

          if (particle.x < -12) particle.x = width + 12;
          if (particle.x > width + 12) particle.x = -12;
          if (particle.y < -12) particle.y = height + 12;
          if (particle.y > height + 12) particle.y = -12;
        }
      }

      const parallaxX = pointer.x * 0.3;
      const parallaxY = pointer.y * 0.3;
      context.save();
      context.globalCompositeOperation = "lighter";
      for (let i = 0; i < particles.length; i += 1) {
        const first = particles[i];
        const x1 = first.x + parallaxX;
        const y1 = first.y + parallaxY;
        for (let j = i + 1; j < particles.length; j += 1) {
          const second = particles[j];
          const dx = x1 - (second.x + parallaxX);
          const dy = y1 - (second.y + parallaxY);
          const distance = Math.sqrt(dx * dx + dy * dy);
          if (distance < 116) {
            const pulse = 0.5 + 0.5 * Math.sin(time * 0.0012 + i * 0.1 + j * 0.04);
            context.strokeStyle = `rgba(100, 220, 234, ${(1 - distance / 116) * (0.035 + pulse * 0.045)})`;
            context.lineWidth = 0.7;
            context.beginPath();
            context.moveTo(x1, y1);
            context.lineTo(second.x + parallaxX, second.y + parallaxY);
            context.stroke();
          }
        }

        context.fillStyle = `rgba(${first.color}, ${first.alpha})`;
        context.beginPath();
        context.arc(x1, y1, first.radius, 0, Math.PI * 2);
        context.fill();
      }
      context.restore();

      drawHelix(time, pointer.x, pointer.y);
    };

    const handlePointerMove = (event) => {
      pointer.targetX = (event.clientX / width - 0.5) * 18;
      pointer.targetY = (event.clientY / height - 0.5) * 18;
    };

    const animate = (time) => {
      frameId = window.requestAnimationFrame(animate);
      if (document.hidden || time - lastFrame < 1000 / 30) return;
      const delta = lastFrame ? Math.min((time - lastFrame) / 1000, 0.05) : 1 / 30;
      lastFrame = time;
      draw(time, delta);
    };

    resize();
    window.addEventListener("resize", resize, { passive: true });
    window.addEventListener("pointermove", handlePointerMove, { passive: true });
    if (!reducedMotion) frameId = window.requestAnimationFrame(animate);

    return () => {
      window.cancelAnimationFrame(frameId);
      window.removeEventListener("resize", resize);
      window.removeEventListener("pointermove", handlePointerMove);
    };
  }, []);

  return <canvas ref={canvasRef} className="microscopic-background" aria-hidden="true" />;
}
