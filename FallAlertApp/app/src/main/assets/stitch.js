(() => {
  const $ = selector => document.querySelector(selector);
  const all = selector => Array.from(document.querySelectorAll(selector));
  const sections = all('main > section');
  const page = $('nav [aria-current]').href.split('/').pop();
  const labels = new Map();
  for (const node of all('span,h1,h2,p')) {
    if (!node.children.length) labels.set(node.textContent.trim(), node);
  }
  function set(label, value) {
    labels.get(label).textContent = value;
  }
  function send(command, value = '') {
    location.href = 'https://fallalert.invalid/' + command + '?value=' + encodeURIComponent(value);
  }
  function activate(node, action) {
    node.onclick = action;
    if (node.tagName !== 'BUTTON') {
      node.tabIndex = 0;
      node.setAttribute('role', 'button');
      node.onkeydown = event => {
        if (event.key === 'Enter' || event.key === ' ') action();
      };
    }
  }
  const status = labels.get('ESP32-C3 Online').parentElement;
  activate(status, () => send('source'));

  function header(s) {
    const source = s.demo ? 'Giả lập' : s.connected ? 'ESP32-C3 Online' : s.waiting ? 'Đang kết nối…' : 'Kết nối thiết bị';
    set('ESP32-C3 Online', source);
    status.style.background = s.connected && !s.demo ? '' : '#E4E2E3';
    status.firstElementChild.style.background = s.connected && !s.demo ? '' : '#75777C';
    const wear = s.demo ? 'Mô phỏng' : !s.connected ? 'Ngoại tuyến' : s.worn ? 'Đang đeo tay' : 'Chưa đo sinh hiệu';
    set('Đang đeo tay · 13:25', wear + ' · ' + s.clock.slice(0, 5));
    set('0', s.count);
  }

  let alarm;
  function home(s) {
    const online = s.connected;
    const ai = s.ai.toFixed(1);
    const smv = s.smv.toFixed(1);
    const threshold = s.smvLimit.toFixed(1);
    const modes = {
      SAFE: ['An toàn', 'Bình thường'],
      CARDIO: ['Nhịp tim', 'Cảnh báo'],
      FALSE_ALARM: ['Vận động mạnh', 'Đã lọc'],
      REAL_FALL: ['Té ngã', 'Cảnh báo']
    };
    const [title, badge] = online ? modes[s.alert ? 'REAL_FALL' : s.mode] : ['Ngoại tuyến', 'Chưa kết nối'];
    set('An toàn', title);
    set('Bình thường', online && s.heart ? (s.heart < 50 || s.heart > 120 ? 'Ngoài ngưỡng' : 'Bình thường') : 'Chưa đo');
    const card = sections[0].querySelector('article');
    const tag = card.querySelector('header > span');
    tag.textContent = badge;
    const danger = s.alert || s.mode === 'CARDIO';
    tag.style.background = danger ? '#FFDAD6' : !online ? '#E4E2E3' : '';
    tag.style.color = danger ? '#93000A' : '';
    card.querySelector('header .material-symbols-outlined').style.color = danger ? '#BA1A1A' : !online ? '#75777C' : '';
    card.querySelector('p:last-child').textContent = online ? s.description : 'Chọn kết nối thiết bị để nhận dữ liệu USB hoặc chạy giả lập.';
    set('Cập nhật: 13:25:17', 'Cập nhật: ' + (online ? s.updated : '—'));
    set('Còi C3: TẮT', 'Còi C3: ' + (!online ? '—' : s.ringing ? 'BÁO' : s.buzzer ? 'BẬT' : 'TẮT'));
    card.querySelector('button').onclick = () => send(online ? 'buzzer' : 'source');
    activate(sections[1].querySelector('[tabindex]'), () => send('settings'));
    set('1. AI Fall ≥ 75%', '1. AI Fall ≥ ' + s.aiLimit + '%');
    set('2. SMV > 16.0', '2. SMV > ' + threshold);
    const gate = (passed, value) => online ? (passed ? 'Đạt' : 'Chưa vượt') + ' (' + value + ')' : '—';
    set('Chưa vượt (4.6%)', gate(s.aiPassed, ai + '%'));
    set('Chưa vượt (11.9)', gate(s.smvPassed, smv));
    set('86', online && s.heart ? s.heart : '—');
    set('99', online && s.oxygen ? s.oxygen : '—');
    set('Tốt (95–100%)', !online || !s.oxygen ? 'Chưa đo' : s.oxygen >= 95 ? '95–100%' : 'Dưới 95%');
    set('11.9', online ? smv : '—');
    set('m/s² · Ngưỡng 16.0', 'm/s² · Ngưỡng ' + threshold);
    set('4.6%', online ? ai + '%' : '—');
    set('· ADL: 95.4%', '· ADL: ' + (online ? (100 - s.ai).toFixed(1) + '%' : '—'));
    const bars = sections[2].querySelectorAll('.h-2 > div');
    bars[0].style.width = (online ? Math.min(100, s.smv / s.smvLimit * 100) : 0) + '%';
    bars[1].style.width = (online ? ai : 0) + '%';

    if (!alarm) {
      alarm = document.createElement('div');
      alarm.className = 'flex flex-col gap-gutter-sm';
      for (let i = 0; i < 2; i++) {
        const button = card.querySelector('button').cloneNode(false);
        alarm.append(button);
      }
      card.insertBefore(alarm, card.querySelector('footer'));
    }
    alarm.hidden = !s.alert;
    if (s.alert) {
      const [cancel, call] = alarm.children;
      cancel.textContent = s.seconds ? 'Tôi ổn · Hủy (' + s.seconds + 's)' : 'Đóng cảnh báo';
      cancel.onclick = () => send('cancel');
      call.hidden = s.demo && !s.seconds;
      call.textContent = s.demo ? 'Mô phỏng SOS ngay' : s.phone ? 'Gọi ' + s.name : 'Cài đặt liên hệ khẩn cấp';
      call.onclick = () => send(s.demo ? 'sos' : 'dial');
    }
  }

  function settings(s) {
    set('esp32_c3_wrist_01 · Pin 84%', s.demo ? 'Giả lập' : s.connected ? 'USB CDC' : 'Ngoại tuyến');
    sections[1].querySelector('button').onclick = () => send('test');
    const fields = [
      ['ai', s.aiLimit, '%', 'Ngưỡng AI (50–100%)'],
      ['smv', s.smvLimit.toFixed(1), ' m/s²', 'Ngưỡng SMV (12–22 m/s²)'],
      ['delay', s.delay, ' giây', 'Độ trễ (5–30 giây)']
    ];
    Array.from(sections[2].querySelectorAll('.font-mono')).forEach((node, index) => {
      const [key, value, suffix, title] = fields[index];
      node.textContent = value + suffix;
      activate(node.parentElement, () => {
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
    all('[role=switch]').forEach((node, index) => {
      const enabled = index ? s.heartAlerts : s.buzzer;
      node.setAttribute('aria-checked', enabled);
      node.style.justifyContent = enabled ? 'flex-end' : 'flex-start';
      node.style.background = enabled ? '' : '#75777C';
      node.onclick = () => send(index ? 'heart' : 'buzzer');
    });
    const contact = labels.get('Anh Minh (Con trai) · 0908 412 889');
    contact.textContent = s.phone ? s.name + ' · ' + s.phone : 'Thêm liên hệ';
    activate(contact.parentElement.parentElement, () => {
      const name = prompt('Họ tên', s.name);
      if (!name) return;
      const phone = prompt('Số điện thoại', s.phone);
      if (phone) send('contact', name.replace(/\|/g, '') + '|' + phone.replace(/\s/g, ''));
    });
    set('Kênh MQTT đang lắng nghe', 'Nguồn dữ liệu');
    set('fall_alert/c3_wrist/telemetry', s.demo ? 'Giả lập' : s.connected ? 'ESP32-C3 · USB CDC' : 'Chưa kết nối');
    set('Ngắt kết nối thiết bị', s.connected || s.waiting ? 'Ngắt kết nối thiết bị' : 'Kết nối thiết bị');
    sections[4].querySelector('button').onclick = () => send(s.connected || s.waiting ? 'disconnect' : 'source');
  }

  const filters = all('button[aria-pressed]');
  const templates = all('main article');
  const styles = filters.map(button => button.className);
  let selected = 0;
  let lastEvents;
  function history(s) {
    const signature = JSON.stringify([selected, s.events]);
    if (signature === lastEvents) return;
    lastEvents = signature;
    filters.forEach((button, index) => {
      button.className = styles[index === selected ? 0 : 1];
      button.setAttribute('aria-pressed', index === selected);
      button.onclick = () => {
        selected = index;
        history(s);
      };
    });
    const category = {FALL: 1, SOS_SENT: 1, CANCELLED: 1, FILTERED: 2, CARDIO: 3};
    const matches = s.events.filter(event => !selected || category[event.kind] === selected);
    const summary = sections[1].querySelectorAll('span');
    summary[0].textContent = matches.length ? 'Sự kiện' : 'Chưa có sự kiện';
    summary[1].textContent = matches.filter(event => category[event.kind] === 1).length + ' ngã · ' + matches.length + ' ghi nhận';
    const list = sections[2];
    list.textContent = '';
    for (const event of matches) {
      const fall = category[event.kind] === 1;
      const item = templates[fall ? 0 : event.kind === 'FILTERED' ? 1 : 3].cloneNode(true);
      item.querySelector('header div span:last-child').textContent = event.day + ' · ' + event.time;
      if (fall) {
        const badge = item.querySelector('header > span');
        badge.textContent = event.kind === 'CANCELLED' ? 'Đã hủy' : 'Té ngã';
        badge.style.color = '#93000A';
        badge.style.background = '#FFDAD6';
      }
      item.querySelector('h2').textContent = event.title;
      const details = item.querySelectorAll('p');
      if (details.length > 1) details[0].remove();
      details[details.length - 1].textContent = event.details;
      list.append(item);
    }
  }

  window.render = state => {
    if (state.tab !== page) return;
    header(state);
    if (page === 'home') home(state);
    if (page === 'history') history(state);
    if (page === 'settings') settings(state);
    document.body.style.visibility = 'visible';
  };
})();

