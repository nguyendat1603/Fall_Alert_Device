(() => {
  const $ = selector => document.querySelector(selector);
  const all = selector => Array.from(document.querySelectorAll(selector));
  const byUi = (name, root = document) => (root ? root.querySelector(`[data-ui="${name}"]`) : null);

  const sections = all('main > section');
  const navCurrent = $('nav [aria-current]');
  const page = navCurrent
    ? (navCurrent.getAttribute('href') || '').split('/').pop().replace(/^#/, '') || 'home'
    : 'home';

  const labels = new Map();
  for (const node of all('span,h1,h2,p')) {
    if (!node.children.length) labels.set(node.textContent.trim(), node);
  }

  function setUiText(uiName, fallbackLabel, value) {
    const target = byUi(uiName) || labels.get(fallbackLabel);
    if (target) target.textContent = value;
    return target;
  }

  function send(command, value = '') {
    location.href = 'https://fallalert.invalid/' + command + '?value=' + encodeURIComponent(value);
  }

  function activate(node, action) {
    if (!node) return;
    node.onclick = action;
    if (node.tagName !== 'BUTTON' && node.tagName !== 'A') {
      node.tabIndex = 0;
      node.setAttribute('role', 'button');
      node.onkeydown = event => {
        if (event.key === 'Enter' || event.key === ' ') {
          event.preventDefault();
          action(event);
        }
      };
    }
  }

  // --- Tactile 3D Press, Micro-Ripple & Command Loading Feedback ---
  const INTERACTIVE_SELECTOR = '.btn-3d, .pill-3d, .card-3d-interactive, .row-3d-interactive, .nav-item-3d, .switch-3d';
  let activePressed = null;

  function spawnRipple(target, event) {
    if (!target || !target.matches('.btn-3d, .pill-3d')) return;
    const rect = target.getBoundingClientRect();
    if (!rect.width || !rect.height) return;
    const size = Math.max(rect.width, rect.height);
    const x = (event.clientX ? event.clientX - rect.left : rect.width / 2) - size / 2;
    const y = (event.clientY ? event.clientY - rect.top : rect.height / 2) - size / 2;
    const ripple = document.createElement('span');
    ripple.className = 'ripple-3d';
    ripple.style.width = size + 'px';
    ripple.style.height = size + 'px';
    ripple.style.left = x + 'px';
    ripple.style.top = y + 'px';
    target.appendChild(ripple);
    setTimeout(() => ripple.remove(), 500);
  }

  document.addEventListener('pointerdown', event => {
    const target = event.target && event.target.closest ? event.target.closest(INTERACTIVE_SELECTOR) : null;
    if (!target) return;
    if (activePressed && activePressed !== target) activePressed.classList.remove('is-pressed');
    activePressed = target;
    target.classList.add('is-pressed');
    spawnRipple(target, event);
  }, { passive: true });

  const releasePress = () => {
    if (activePressed) {
      activePressed.classList.remove('is-pressed');
      activePressed = null;
    }
  };
  document.addEventListener('pointerup', releasePress, { passive: true });
  document.addEventListener('pointercancel', releasePress, { passive: true });
  document.addEventListener('pointerleave', releasePress, { passive: true });

  function triggerButtonLoading(btn, durationMs = 900) {
    if (!btn) return;
    if (btn._loadTimer) clearTimeout(btn._loadTimer);
    btn.classList.add('is-loading');

    const existingSpinner = btn.querySelector('.spinner-3d');
    if (existingSpinner) {
      if (existingSpinner.hidden) {
        existingSpinner.hidden = false;
        existingSpinner.dataset.wasHidden = '1';
      }
    } else {
      const spinner = document.createElement('span');
      spinner.className = 'spinner-3d';
      spinner.setAttribute('data-temp-spinner', '1');
      spinner.setAttribute('aria-hidden', 'true');
      btn.prepend(spinner);
    }

    btn._loadTimer = setTimeout(() => {
      btn.classList.remove('is-loading');
      const temp = btn.querySelector('[data-temp-spinner="1"]');
      if (temp) temp.remove();
      const kept = btn.querySelector('.spinner-3d[data-was-hidden="1"]');
      if (kept) {
        kept.hidden = true;
        delete kept.dataset.wasHidden;
      }
      btn._loadTimer = null;
    }, durationMs);
  }

  function setHeroImage(img, nextSrc, stateFlag) {
    if (!img) return;
    if (img.dataset.srcKey !== nextSrc) {
      img.dataset.srcKey = nextSrc;
      img.style.display = '';
      img.onerror = () => {
        img.style.display = 'none';
      };
      img.src = nextSrc;
    }
    const wrapper = img.closest('.hero-img-3d');
    if (wrapper) {
      wrapper.classList.toggle('is-alert', stateFlag === 'alert');
      wrapper.classList.toggle('is-loading', stateFlag === 'loading');
    }
  }

  function setShimmer(node, active) {
    if (!node) return;
    node.classList.toggle('is-loading-shimmer', Boolean(active));
  }

  function setToneClasses(node, tone, prefix = 'pill-3d') {
    if (!node) return;
    node.classList.remove(`${prefix}-safe`, `${prefix}-warning`, `${prefix}-danger`, `${prefix}-neutral`);
    if (tone) node.classList.add(`${prefix}-${tone}`);
  }

  // --- Shared Header & Bottom Navigation ---
  const connPill = byUi('conn-pill') || (labels.get('ESP32-C3 Online') ? labels.get('ESP32-C3 Online').parentElement : null);
  activate(connPill, () => {
    triggerButtonLoading(connPill, 600);
    send('source');
  });

  function header(s) {
    const isWaiting = Boolean(s.waiting && !s.connected && !s.demo);
    const source = s.demo
      ? 'Giả lập'
      : s.mqttConnected
        ? (s.esp32Online ? 'ESP32-C3 · MQTT' : 'MQTT Online')
        : s.connected
          ? 'ESP32-C3 Online'
          : isWaiting
            ? 'Đang kết nối…'
            : 'Kết nối thiết bị';

    setUiText('conn-label', 'ESP32-C3 Online', source);

    if (connPill) {
      if (connPill.classList.contains('pill-3d')) {
        const tone = s.connected && !s.demo ? 'safe' : isWaiting ? 'warning' : 'neutral';
        setToneClasses(connPill, tone, 'pill-3d');
      } else {
        connPill.style.background = s.connected && !s.demo ? '' : '#E4E2E3';
      }

      const dot = byUi('conn-dot') || connPill.firstElementChild;
      const spinner = byUi('conn-spinner');
      if (spinner) spinner.hidden = !isWaiting;
      if (dot) {
        dot.hidden = isWaiting;
        if (s.connected && !s.demo) {
          dot.style.background = '#0D9488';
          dot.style.color = '#0D9488';
          dot.classList.add('radar-ping-3d');
        } else {
          dot.style.background = s.demo ? '#0D9488' : '#64748B';
          dot.classList.remove('radar-ping-3d');
        }
      }
    }

    const wear = s.demo
      ? 'Mô phỏng'
      : !s.connected
        ? (isWaiting ? 'Đang kết nối' : 'Ngoại tuyến')
        : s.worn
          ? 'Đang đeo tay'
          : 'Chưa đo sinh hiệu';
    const clock = typeof s.clock === 'string' ? s.clock.slice(0, 5) : '--:--';
    setUiText('header-sub', 'Đang đeo tay · 13:25', wear + ' · ' + clock);

    const badgeCount = s.count ?? 0;
    const navBadge = setUiText('nav-history-badge', '0', badgeCount);
    if (navBadge && navBadge.parentElement && navBadge.parentElement.hasAttribute('aria-label')) {
      navBadge.parentElement.setAttribute('aria-label', `${badgeCount} sự kiện`);
    }
  }

  // --- Home Page ---
  let alarmFallback;
  function home(s) {
    const online = Boolean(s.connected);
    const isWaiting = Boolean(s.waiting && !online && !s.demo);
    const aiVal = Number.isFinite(s.ai) ? s.ai : 0;
    const smvVal = Number.isFinite(s.smv) ? s.smv : 0;
    const smvLimit = Number.isFinite(s.smvLimit) && s.smvLimit > 0 ? s.smvLimit : 16;
    const ai = aiVal.toFixed(1);
    const smv = smvVal.toFixed(1);
    const threshold = smvLimit.toFixed(1);

    const modes = {
      SAFE: ['An toàn', 'Bình thường'],
      CARDIO: ['Nhịp tim', 'Cảnh báo'],
      FALSE_ALARM: ['Vận động mạnh', 'Đã lọc'],
      REAL_FALL: ['Té ngã', 'Cảnh báo'],
      ELDERLY_MUTED_FALL: ['Té ngã · Đã tắt còi', 'KHẨN CẤP']
    };
    const activeKey = s.mode === 'ELDERLY_MUTED_FALL' ? 'ELDERLY_MUTED_FALL' : s.alert ? 'REAL_FALL' : s.mode;
    const [title, badge] = online
      ? (modes[activeKey] || modes.SAFE)
      : isWaiting
        ? ['Đang kết nối…', 'Đang chờ']
        : ['Ngoại tuyến', 'Chưa kết nối'];

    setUiText('hero-title', 'An toàn', title);

    const isEmergency = Boolean(s.alert || s.mode === 'REAL_FALL' || s.mode === 'ELDERLY_MUTED_FALL');
    const isWarning = Boolean(!isEmergency && (s.mode === 'CARDIO' || s.mode === 'FALSE_ALARM'));
    const isDangerTone = Boolean(isEmergency || s.mode === 'CARDIO');

    const heroCard = byUi('hero-card') || (sections[0] ? sections[0].querySelector('article') : null);
    if (heroCard) {
      heroCard.classList.remove('hero-safe', 'hero-warning', 'hero-danger', 'hero-offline');
      if (!online) heroCard.classList.add('hero-offline');
      else if (isEmergency) heroCard.classList.add('hero-danger');
      else if (isWarning) heroCard.classList.add('hero-warning');
      else heroCard.classList.add('hero-safe');
    }

    const heroImg = byUi('hero-3d-img');
    const imgSrc = isEmergency
      ? 'icons3d/sos_alarm.png'
      : isWarning
        ? 'icons3d/wrist_band.png'
        : 'icons3d/shield_safe.png';
    setHeroImage(heroImg, imgSrc, isEmergency ? 'alert' : isWaiting ? 'loading' : 'idle');

    const heroBadge = byUi('hero-badge') || (heroCard ? heroCard.querySelector('header > span') : null);
    if (heroBadge) {
      heroBadge.textContent = badge;
      if (heroBadge.classList.contains('pill-3d')) {
        setToneClasses(
          heroBadge,
          !online ? (isWaiting ? 'warning' : 'neutral') : isEmergency ? 'danger' : isWarning ? 'warning' : 'safe',
          'pill-3d'
        );
      } else {
        heroBadge.style.background = isDangerTone ? '#FFDAD6' : !online ? '#E4E2E3' : '';
        heroBadge.style.color = isDangerTone ? '#93000A' : '';
      }
    }

    const legacyHeroIcon = heroCard ? heroCard.querySelector('header .material-symbols-outlined') : null;
    if (legacyHeroIcon) {
      legacyHeroIcon.style.color = isDangerTone ? '#E11D48' : !online ? '#64748B' : '#0D9488';
    }

    const heroDesc = byUi('hero-desc') || (heroCard ? heroCard.querySelector('p:last-child') : null);
    if (heroDesc) {
      heroDesc.textContent = online
        ? (s.description || 'Đang giám sát chuyển động cổ tay liên tục.')
        : isWaiting
          ? 'Đang thiết lập kết nối tới cảm biến ESP32-C3 qua MQTT/USB…'
          : 'Chọn kết nối thiết bị để nhận dữ liệu MQTT/USB hoặc chạy giả lập.';
    }

    setUiText('hero-updated', 'Cập nhật: 13:25:17', 'Cập nhật: ' + (online ? (s.updated || '—') : '—'));
    setUiText(
      'buzzer-label',
      'Còi C3: TẮT',
      s.elderlyMuted
        ? '🔕 Người đeo đã tự tắt còi C3'
        : 'Còi C3: ' + (!online ? '—' : s.ringing ? 'BÁO' : s.buzzer ? 'BẬT' : 'TẮT')
    );

    const buzzerBtn = byUi('buzzer-btn') || (heroCard ? heroCard.querySelector('footer button') : null);
    if (buzzerBtn) {
      buzzerBtn.onclick = () => {
        if (online) triggerButtonLoading(buzzerBtn, 900);
        send(online ? 'buzzer' : 'source');
      };
    }

    // Alarm inline actions (cancel + SOS/call)
    let alarmActions = byUi('alarm-actions');
    if (!alarmActions && heroCard) {
      if (!alarmFallback) {
        alarmFallback = document.createElement('div');
        alarmFallback.className = 'flex flex-col gap-gutter-sm';
        for (let i = 0; i < 2; i++) {
          const fallbackBtn = document.createElement('button');
          fallbackBtn.type = 'button';
          fallbackBtn.className = i === 0 ? 'btn-3d btn-3d-teal w-full py-gutter-md px-gutter-lg text-label-lg' : 'btn-3d btn-3d-danger w-full py-gutter-md px-gutter-lg text-label-lg';
          alarmFallback.append(fallbackBtn);
        }
        heroCard.insertBefore(alarmFallback, heroCard.querySelector('footer'));
      }
      alarmActions = alarmFallback;
    }

    if (alarmActions) {
      alarmActions.hidden = !s.alert;
      if (s.alert) {
        const cancelBtn = byUi('cancel-btn', alarmActions) || alarmActions.children[0];
        const sosBtn = byUi('sos-btn', alarmActions) || alarmActions.children[1];
        if (cancelBtn) {
          const cancelLabel = cancelBtn.querySelector('[data-ui="cancel-label"]') || cancelBtn;
          cancelLabel.textContent = s.seconds ? 'Tôi ổn · Hủy (' + s.seconds + 's)' : 'Đóng cảnh báo';
          cancelBtn.onclick = () => {
            triggerButtonLoading(cancelBtn, 850);
            send('cancel');
          };
        }
        if (sosBtn) {
          sosBtn.hidden = Boolean(s.demo && !s.seconds);
          const sosLabel = sosBtn.querySelector('[data-ui="sos-label"]') || sosBtn;
          sosLabel.textContent = s.demo
            ? 'Mô phỏng SOS ngay'
            : s.phone
              ? 'Gọi ' + s.name
              : 'Cài đặt liên hệ khẩn cấp';
          sosBtn.onclick = () => send(s.demo ? 'sos' : 'dial');
        }
      }
    }

    // 2-Tier Guardrail Summary
    const guardrailCard = byUi('guardrail-card') || (sections[1] ? sections[1].querySelector('[tabindex]') : null);
    activate(guardrailCard, () => send('settings'));

    setUiText('ai-rule-label', '1. AI Fall ≥ 75%', '1. AI Fall ≥ ' + (s.aiLimit ?? 75) + '%');
    setUiText('smv-rule-label', '2. SMV > 16.0', '2. SMV > ' + threshold);
    const gate = (passed, value) => (online ? (passed ? 'Đạt' : 'Chưa vượt') + ' (' + value + ')' : '—');
    const aiRuleVal = setUiText('ai-rule-val', 'Chưa vượt (4.6%)', gate(s.aiPassed, ai + '%'));
    const smvRuleVal = setUiText('smv-rule-val', 'Chưa vượt (11.9)', gate(s.smvPassed, smv));
    setShimmer(aiRuleVal, isWaiting);
    setShimmer(smvRuleVal, isWaiting);

    const aiRuleIcon = byUi('ai-rule-icon');
    if (aiRuleIcon) {
      aiRuleIcon.style.color = !online ? '#64748B' : s.aiPassed ? '#E11D48' : '#0D9488';
    }
    const smvRuleIcon = byUi('smv-rule-icon');
    if (smvRuleIcon) {
      smvRuleIcon.style.color = !online ? '#64748B' : s.smvPassed ? '#E11D48' : '#0D9488';
    }

    // Vitals: Heart Rate & SpO2
    const hrValEl = setUiText('hr-val', '86', online && s.heart ? s.heart : '—');
    const hrOk = !online || !s.heart || (s.heart >= 50 && s.heart <= 120);
    const hrStatusEl = setUiText(
      'hr-status',
      'Bình thường',
      online && s.heart ? (hrOk ? 'Bình thường' : 'Ngoài ngưỡng') : 'Chưa đo'
    );
    setShimmer(hrValEl, isWaiting);
    if (hrStatusEl) {
      hrStatusEl.style.color = !online || !s.heart ? '#64748B' : hrOk ? '#0D9488' : '#E11D48';
    }

    const heartIcon = document.querySelector('.heartbeat-3d');
    if (heartIcon) {
      heartIcon.style.animationPlayState = online && s.heart ? 'running' : 'paused';
    }

    const spo2ValEl = setUiText('spo2-val', '99', online && s.oxygen ? s.oxygen : '—');
    const spo2Ok = !online || !s.oxygen || s.oxygen >= 95;
    const spo2StatusEl = setUiText(
      'spo2-status',
      'Tốt (95–100%)',
      !online || !s.oxygen ? 'Chưa đo' : s.oxygen >= 95 ? 'Tốt (95–100%)' : 'Dưới 95%'
    );
    setShimmer(spo2ValEl, isWaiting);
    if (spo2StatusEl) {
      spo2StatusEl.style.color = !online || !s.oxygen ? '#64748B' : spo2Ok ? '#0D9488' : '#D97706';
    }

    // Kinematics: SMV & AI Fall bars
    const smvValEl = setUiText('smv-val', '11.9', online ? smv : '—');
    setUiText('smv-sub', 'm/s² · Ngưỡng 16.0', 'm/s² · Ngưỡng ' + threshold);
    const aiValEl = setUiText('ai-val', '4.6%', online ? ai + '%' : '—');
    setUiText('ai-sub', '· ADL: 95.4%', '· ADL: ' + (online ? (100 - aiVal).toFixed(1) + '%' : '—'));
    setShimmer(smvValEl, isWaiting);
    setShimmer(aiValEl, isWaiting);

    const fallbackBars = sections[2] ? sections[2].querySelectorAll('.h-2 > div, .track-3d > div') : [];
    const smvBar = byUi('smv-bar') || fallbackBars[0];
    const aiBar = byUi('ai-bar') || fallbackBars[1];

    const smvPct = online ? Math.min(100, Math.max(0, (smvVal / smvLimit) * 100)) : 0;
    const aiPct = online ? Math.min(100, Math.max(0, aiVal)) : 0;

    if (smvBar) {
      smvBar.style.width = smvPct.toFixed(1) + '%';
      if (smvBar.classList.contains('fill-3d')) {
        smvBar.classList.remove('fill-3d-danger', 'fill-3d-amber', 'fill-3d-slate');
        smvBar.classList.add(s.smvPassed ? 'fill-3d-danger' : smvPct >= 75 ? 'fill-3d-amber' : 'fill-3d-slate');
      }
      if (smvBar.parentElement && smvBar.parentElement.getAttribute('role') === 'progressbar') {
        smvBar.parentElement.setAttribute('aria-valuenow', String(Math.round(smvPct)));
      }
    }

    if (aiBar) {
      aiBar.style.width = aiPct.toFixed(1) + '%';
      if (aiBar.classList.contains('fill-3d')) {
        aiBar.classList.remove('fill-3d-danger', 'fill-3d-amber', 'fill-3d-slate');
        if (s.aiPassed) aiBar.classList.add('fill-3d-danger');
        else if (aiPct >= 45) aiBar.classList.add('fill-3d-amber');
      }
      if (aiBar.parentElement && aiBar.parentElement.getAttribute('role') === 'progressbar') {
        aiBar.parentElement.setAttribute('aria-valuenow', String(Math.round(aiPct)));
      }
    }
  }

  // --- Settings Page ---
  function settings(s) {
    const isWaiting = Boolean(s.waiting && !s.connected && !s.demo);
    const deviceLabel = s.demo
      ? 'Giả lập'
      : s.mqttConnected
        ? (s.esp32Online ? 'MQTT · ESP32-C3' : 'MQTT · Đang chờ')
        : s.connected
          ? 'USB CDC'
          : isWaiting
            ? 'Đang kết nối…'
            : 'Ngoại tuyến';
    setUiText('device-sub', 'esp32_c3_wrist_01 · Pin 84%', deviceLabel);

    const testBtn = byUi('test-buzzer-btn') || (sections[1] ? sections[1].querySelector('button') : null);
    if (testBtn) {
      testBtn.onclick = () => {
        triggerButtonLoading(testBtn, 950);
        send('test');
      };
    }

    const fields = [
      ['ai', 'cfg-ai-row', 'cfg-ai-val', s.aiLimit, '%', 'Ngưỡng AI (50–100%)'],
      ['smv', 'cfg-smv-row', 'cfg-smv-val', Number(s.smvLimit).toFixed(1), ' m/s²', 'Ngưỡng SMV (12–22 m/s²)'],
      ['delay', 'cfg-delay-row', 'cfg-delay-val', s.delay, ' giây', 'Độ trễ (5–30 giây)']
    ];
    const monoNodes = sections[2] ? Array.from(sections[2].querySelectorAll('.font-mono')) : [];
    fields.forEach(([key, rowUi, valUi, value, suffix, title], index) => {
      const valNode = byUi(valUi) || monoNodes[index];
      const rowNode = byUi(rowUi) || (valNode ? valNode.parentElement : null);
      if (valNode) valNode.textContent = value + suffix;
      activate(rowNode, () => {
        const input = prompt(title, value);
        if (input === null) return;
        const number = Number(input.replace(',', '.'));
        if (!Number.isFinite(number) || number <= 0 || (key === 'delay' && (number < 5 || number > 30))) {
          alert(title);
          return;
        }
        send(key, Math.round(number * (key === 'smv' ? 10 : 1)));
      });
    });

    const switches = [
      [byUi('switch-buzzer'), 'buzzer', s.buzzer],
      [byUi('switch-heart'), 'heart', s.heartAlerts]
    ];
    const fallbackSwitches = all('[role=switch]');
    switches.forEach(([explicitNode, cmd, enabled], index) => {
      const node = explicitNode || fallbackSwitches[index];
      if (!node) return;
      const isOn = Boolean(enabled);
      node.setAttribute('aria-checked', String(isOn));
      if (!node.classList.contains('switch-3d')) {
        node.style.justifyContent = isOn ? 'flex-end' : 'flex-start';
        node.style.background = isOn ? '' : '#75777C';
      }
      node.onclick = () => send(cmd);
    });

    const contactVal = setUiText(
      'contact-val',
      'Anh Minh (Con trai) · 0908 412 889',
      s.phone ? s.name + ' · ' + s.phone : 'Thêm liên hệ'
    );
    const contactRow = byUi('contact-row') || (contactVal ? contactVal.parentElement.parentElement : null);
    activate(contactRow, () => {
      const name = prompt('Họ tên', s.name || '');
      if (!name) return;
      const phone = prompt('Số điện thoại', s.phone || '');
      if (phone) send('contact', name.replace(/\|/g, '') + '|' + phone.replace(/\s/g, ''));
    });

    setUiText('source-label', 'Kênh MQTT đang lắng nghe', 'Nguồn dữ liệu');
    const sourceText = s.demo
      ? 'Giả lập'
      : s.mqttConnected
        ? 'MQTT · broker.emqx.io'
        : s.connected
          ? 'ESP32-C3 · USB CDC'
          : isWaiting
            ? 'Đang kết nối…'
            : 'Chưa kết nối';
    setUiText('source-val', 'fall_alert/c3_wrist/telemetry', sourceText);

    const activeOrWaiting = Boolean(s.connected || s.waiting);
    setUiText(
      'disconnect-label',
      'Ngắt kết nối thiết bị',
      activeOrWaiting ? 'Ngắt kết nối thiết bị' : 'Kết nối thiết bị'
    );
    const disconnectBtn = byUi('disconnect-btn') || (sections[4] ? sections[4].querySelector('button') : null);
    if (disconnectBtn) {
      if (disconnectBtn.classList.contains('btn-3d')) {
        disconnectBtn.classList.remove('btn-3d-danger-soft', 'btn-3d-teal');
        disconnectBtn.classList.add(activeOrWaiting ? 'btn-3d-danger-soft' : 'btn-3d-teal');
      }
      disconnectBtn.onclick = () => {
        triggerButtonLoading(disconnectBtn, 750);
        send(activeOrWaiting ? 'disconnect' : 'source');
      };
    }
  }

  // --- History Page ---
  const filterContainer = byUi('history-filters');
  const filters = filterContainer
    ? Array.from(filterContainer.querySelectorAll('button[aria-pressed]'))
    : all('button[aria-pressed]');
  const filterStyles = filters.map(button => button.className);

  const historyList = byUi('history-list') || sections[2] || null;
  const legacyTemplates = all('main article');
  const tplFall = byUi('tpl-fall') || legacyTemplates[0] || null;
  const tplFiltered = byUi('tpl-filtered') || legacyTemplates[1] || tplFall;
  const tplCardio = byUi('tpl-cardio') || legacyTemplates[3] || legacyTemplates[2] || tplFall;

  let selected = 0;
  let lastEvents;
  function history(s) {
    const events = Array.isArray(s.events) ? s.events : [];
    const signature = JSON.stringify([selected, events]);
    if (signature === lastEvents) return;
    lastEvents = signature;

    filters.forEach((button, index) => {
      const isSelected = index === selected;
      if (filterStyles.length >= 2 && !button.classList.contains('pill-3d')) {
        button.className = filterStyles[isSelected ? 0 : 1];
      }
      button.setAttribute('aria-pressed', String(isSelected));
      button.onclick = () => {
        selected = index;
        history(s);
      };
    });

    const category = { FALL: 1, SOS_SENT: 1, CANCELLED: 1, FILTERED: 2, CARDIO: 3 };
    const matches = events.filter(event => !selected || category[event.kind] === selected);

    const summaryTitle = byUi('history-summary-title') || (sections[1] ? sections[1].querySelectorAll('span')[0] : null);
    const summaryCount = byUi('history-summary-count') || (sections[1] ? sections[1].querySelectorAll('span')[1] : null);
    if (summaryTitle) summaryTitle.textContent = matches.length ? 'Sự kiện' : 'Chưa có sự kiện';
    if (summaryCount) {
      summaryCount.textContent =
        matches.filter(event => category[event.kind] === 1).length + ' ngã · ' + matches.length + ' ghi nhận';
    }

    if (!historyList) return;
    historyList.textContent = '';

    if (!matches.length) {
      const empty = document.createElement('div');
      empty.className = 'card-3d-subtle p-gutter-lg text-center font-body text-body-md';
      empty.style.color = '#64748B';
      empty.textContent = 'Chưa có sự kiện nào trong mục này.';
      historyList.append(empty);
      return;
    }

    for (const event of matches) {
      const isFall = category[event.kind] === 1;
      const sourceTpl = isFall ? tplFall : event.kind === 'FILTERED' ? tplFiltered : tplCardio;
      if (!sourceTpl) continue;
      const item = sourceTpl.cloneNode(true);
      item.removeAttribute('data-ui');
      item.hidden = false;

      const timeNode =
        byUi('event-time', item) ||
        item.querySelector('header > div > span:last-child') ||
        item.querySelector('header div span:last-child');
      if (timeNode) timeNode.textContent = event.day + ' · ' + event.time;

      if (isFall) {
        const badge = byUi('event-badge', item) || item.querySelector('header > span');
        if (badge) {
          const isCancelled = event.kind === 'CANCELLED';
          badge.textContent = isCancelled ? 'Đã hủy' : 'Té ngã';
          if (badge.classList.contains('pill-3d')) {
            setToneClasses(badge, isCancelled ? 'warning' : 'danger', 'pill-3d');
          } else {
            badge.style.color = '#93000A';
            badge.style.background = '#FFDAD6';
          }
        }
      }

      const titleNode = byUi('event-title', item) || item.querySelector('h2');
      if (titleNode) titleNode.textContent = event.title;

      const detailsNode = byUi('event-details', item);
      if (detailsNode) {
        for (const p of item.querySelectorAll('p')) {
          if (p !== detailsNode) p.remove();
        }
        detailsNode.textContent = event.details;
      } else {
        const details = item.querySelectorAll('p');
        if (details.length > 1) details[0].remove();
        if (details.length) details[details.length - 1].textContent = event.details;
      }

      historyList.append(item);
    }
  }

  window.render = state => {
    if (!state || state.tab !== page) return;
    header(state);
    if (page === 'home') home(state);
    if (page === 'history') history(state);
    if (page === 'settings') settings(state);
    document.body.style.visibility = 'visible';
  };
})();
