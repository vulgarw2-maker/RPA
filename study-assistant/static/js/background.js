/* ═══════════════════════════════════════════
   动态背景交互 — 炫彩星河版
   ═══════════════════════════════════════════ */
(function() {
  'use strict';

  // ─── 创建核心容器 ───
  const wrap = document.createElement('div');
  wrap.className = 'bg-effects';
  document.body.prepend(wrap);

  // ─── 1. 渐变背景动画层 ───
  const grad = document.createElement('div');
  grad.className = 'bg-gradient-anim';
  wrap.appendChild(grad);

  // ─── 2. 动态网格 ───
  const grid = document.createElement('div');
  grid.className = 'bg-grid-dynamic';
  wrap.appendChild(grid);

  // ─── 3. 鼠标跟随光晕 ───
  const glow = document.createElement('div');
  glow.className = 'mouse-glow';
  wrap.appendChild(glow);

  // ─── 4. 粒子 + 连线系统 ───
  const canvas = document.createElement('canvas');
  canvas.className = 'particle-canvas';
  wrap.appendChild(canvas);
  const ctx = canvas.getContext('2d');

  let W, H;
  const particles = [];
  const PARTICLE_COUNT = 50;
  const CONNECTION_DIST = 150;
  const COLORS = [
    '99,102,241',   // 靛蓝
    '139,92,246',   // 紫色
    '168,85,247',   // 紫罗兰
    '59,130,246',   // 蓝色
    '16,185,129',   // 翠绿
    '236,72,153',   // 粉色
  ];

  function resize() {
    W = canvas.width = window.innerWidth;
    H = canvas.height = window.innerHeight;
  }
  window.addEventListener('resize', resize);
  resize();

  class Particle {
    constructor() { this.reset(); }
    reset() {
      this.x = Math.random() * W;
      this.y = Math.random() * H;
      this.size = 1.5 + Math.random() * 3;
      this.speedX = (Math.random() - 0.5) * 0.8;
      this.speedY = (Math.random() - 0.5) * 0.8;
      this.color = COLORS[Math.floor(Math.random() * COLORS.length)];
      this.opacity = 0.3 + Math.random() * 0.5;
      this.pulse = Math.random() * Math.PI * 2;
      this.pulseSpeed = 0.01 + Math.random() * 0.02;
    }
    update() {
      this.x += this.speedX;
      this.y += this.speedY;
      this.pulse += this.pulseSpeed;
      if (this.x < 0 || this.x > W) this.speedX *= -1;
      if (this.y < 0 || this.y > H) this.speedY *= -1;
    }
    draw() {
      const pulseOpacity = this.opacity * (0.6 + 0.4 * Math.sin(this.pulse));
      ctx.beginPath();
      ctx.arc(this.x, this.y, this.size, 0, Math.PI * 2);
      ctx.fillStyle = `rgba(${this.color}, ${pulseOpacity})`;
      ctx.fill();

      // 发光光晕
      const glowSize = this.size * 4;
      const grd = ctx.createRadialGradient(this.x, this.y, 0, this.x, this.y, glowSize);
      grd.addColorStop(0, `rgba(${this.color}, ${pulseOpacity * 0.3})`);
      grd.addColorStop(1, `rgba(${this.color}, 0)`);
      ctx.fillStyle = grd;
      ctx.beginPath();
      ctx.arc(this.x, this.y, glowSize, 0, Math.PI * 2);
      ctx.fill();
    }
  }

  for (let i = 0; i < PARTICLE_COUNT; i++) particles.push(new Particle());

  // ─── 5. 鼠标交互 ───
  let mouseX = -999, mouseY = -999;

  document.addEventListener('mousemove', (e) => {
    mouseX = e.clientX;
    mouseY = e.clientY;
  });
  document.addEventListener('mouseleave', () => { mouseX = -999; mouseY = -999; });

  // ─── 6. 主渲染循环 ───
  let glowX = -150, glowY = -150;

  function animate() {
    ctx.clearRect(0, 0, W, H);

    // 更新粒子
    particles.forEach(p => p.update());

    // 绘制连线
    for (let i = 0; i < particles.length; i++) {
      for (let j = i + 1; j < particles.length; j++) {
        const dx = particles[i].x - particles[j].x;
        const dy = particles[i].y - particles[j].y;
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < CONNECTION_DIST) {
          const opacity = (1 - dist / CONNECTION_DIST) * 0.15;
          ctx.beginPath();
          ctx.moveTo(particles[i].x, particles[i].y);
          ctx.lineTo(particles[j].x, particles[j].y);
          ctx.strokeStyle = `rgba(99, 102, 241, ${opacity})`;
          ctx.lineWidth = 0.8;
          ctx.stroke();
        }
      }
    }

    // 鼠标连接线
    if (mouseX > 0 && mouseY > 0) {
      particles.forEach(p => {
        const dx = p.x - mouseX;
        const dy = p.y - mouseY;
        const dist = Math.sqrt(dx * dx + dy * dy);
        if (dist < CONNECTION_DIST * 1.2) {
          const opacity = (1 - dist / (CONNECTION_DIST * 1.2)) * 0.25;
          ctx.beginPath();
          ctx.moveTo(p.x, p.y);
          ctx.lineTo(mouseX, mouseY);
          ctx.strokeStyle = `rgba(139, 92, 246, ${opacity})`;
          ctx.lineWidth = 1.2;
          ctx.stroke();
        }
      });
    }

    // 绘制粒子
    particles.forEach(p => p.draw());

    // 鼠标光晕跟随（平滑）
    glowX += (mouseX - glowX) * 0.06;
    glowY += (mouseY - glowY) * 0.06;
    glow.style.transform = `translate(${glowX - 150}px, ${glowY - 150}px)`;

    requestAnimationFrame(animate);
  }
  animate();

  // ─── 7. 卡片入场动画 ───
  const observer = new IntersectionObserver((entries) => {
    entries.forEach(entry => {
      if (entry.isIntersecting) {
        entry.target.classList.add('card-visible');
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.05, rootMargin: '0px 0px -40px 0px' });

  document.querySelectorAll('.card').forEach(card => {
    card.classList.add('card-hidden');
    observer.observe(card);
  });

  // ─── 8. 导航栏滚动阴影 ───
  const navbar = document.querySelector('.navbar');
  window.addEventListener('scroll', () => {
    navbar.style.boxShadow = window.scrollY > 20
      ? '0 4px 30px rgba(0,0,0,0.1)'
      : 'none';
  });

  // ─── 9. 卡片 3D 倾斜 ───
  document.querySelectorAll('.card, .knowledge-card, .history-item').forEach(card => {
    card.addEventListener('mousemove', (e) => {
      const rect = card.getBoundingClientRect();
      const x = (e.clientX - rect.left) / rect.width;
      const y = (e.clientY - rect.top) / rect.height;
      card.style.setProperty('--tilt-x', ((y - 0.5) * -4) + 'deg');
      card.style.setProperty('--tilt-y', ((x - 0.5) * 4) + 'deg');
    });
    card.addEventListener('mouseleave', () => {
      card.style.setProperty('--tilt-x', '0deg');
      card.style.setProperty('--tilt-y', '0deg');
    });
  });

  // ─── 10. 按钮涟漪 ───
  document.querySelectorAll('.btn').forEach(btn => {
    btn.addEventListener('mousedown', (e) => {
      const rect = btn.getBoundingClientRect();
      btn.style.setProperty('--ripple-x', ((e.clientX - rect.left) / rect.width * 100) + '%');
      btn.style.setProperty('--ripple-y', ((e.clientY - rect.top) / rect.height * 100) + '%');
    });
  });

})();
