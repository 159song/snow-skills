/* learn-socratic 进度面板。
   每 2 秒重新加载 state.js（用 <script>，这样直接双击打开文件时也能用），内容有变化才重画。
   页面只读：没有任何输入，状态里的文字一律按纯文本写入。
   这个文件由 skill 发布，`workspace.py init` 会覆盖它。 */
(function () {
  'use strict';

  var POLL_MS = 2000;
  var STALE_MS = 30 * 60 * 1000;
  var RECENT_RECORDS = 10;
  var LEVELS = ['没听过', '听说过', '能跟上', '有人帮能做', '能独立做', '能教别人'];
  var STATUS = { diagnosing: '摸底中', learning: '学习中', graduated: '已结业' };
  var VERDICT = {
    correct: { text: '对', tone: 'good' },
    partial: { text: '部分对', tone: 'warn' },
    wrong: { text: '错', tone: 'bad' }
  };
  var PAGE_LINK = /^(lessons|reference)\/[A-Za-z0-9._-]+\.html$/;

  var root = document.getElementById('app');
  var shown = null;      // the state currently on screen
  var shownJson = '';
  var problem = '';      // why the latest poll failed, or ''

  function el(tag, className, text) {
    var node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function list(value) { return Array.isArray(value) ? value : []; }

  function level(value) {
    var n = Number(value);
    return isFinite(n) ? Math.max(0, Math.min(5, Math.round(n))) : 0;
  }

  function ago(ms) {
    var minutes = Math.floor(ms / 60000);
    if (minutes < 1) return '刚刚';
    if (minutes < 60) return minutes + ' 分钟前';
    var hours = Math.floor(minutes / 60);
    if (hours < 24) return hours + ' 小时前';
    return Math.floor(hours / 24) + ' 天前';
  }

  function clock(date) {
    function two(n) { return (n < 10 ? '0' : '') + n; }
    return date.getFullYear() + '-' + two(date.getMonth() + 1) + '-' + two(date.getDate()) +
      ' ' + two(date.getHours()) + ':' + two(date.getMinutes());
  }

  function header(state, skills) {
    var head = el('header');
    var kicker = el('p', 'kicker', '苏格拉底式学习 · ');
    kicker.appendChild(el('span', 'chip', STATUS[state.status] || '学习中'));
    head.appendChild(kicker);
    head.appendChild(el('h1', '', state.topic || '未命名主题'));
    if (state.mission) head.appendChild(el('p', 'lede', state.mission));

    var earned = 0;
    var needed = 0;
    skills.forEach(function (skill) {
      var target = level(skill.target) || 4;
      earned += Math.min(level(skill.level), target);
      needed += target;
    });
    if (needed > 0) {
      var percent = Math.round((earned / needed) * 100);
      var overall = el('div', 'overall');
      overall.appendChild(el('span', '', '总体进度'));
      var track = el('div', 'track');
      var fill = el('div', 'fill');
      fill.style.width = percent + '%';
      track.appendChild(fill);
      overall.appendChild(track);
      overall.appendChild(el('span', '', percent + '%'));
      head.appendChild(overall);
    }
    return head;
  }

  function skillMap(state, skills) {
    var panel = el('section', 'panel');
    panel.appendChild(el('h2', '', '技能图'));
    if (!skills.length) {
      panel.appendChild(el('p', 'empty', '摸底结束后，这里会列出各个子技能和等级。'));
      return panel;
    }
    skills.forEach(function (skill) {
      var now = level(skill.level);
      var target = level(skill.target) || 4;
      var row = el('div', 'skill');
      if (skill.id === state.focus) row.classList.add('focus');
      if (now >= target) row.classList.add('met');

      var name = el('div', 'name', skill.name || skill.id);
      if (skill.id === state.focus) name.appendChild(el('span', 'chip', '当前重点'));
      if (now >= target) name.appendChild(el('span', 'chip good', '已达标'));
      row.appendChild(name);

      var meter = el('div', 'meter');
      var segments = el('div', 'segments');
      for (var i = 1; i <= 5; i += 1) {
        var segment = el('i');
        if (i <= now) segment.classList.add('on');
        if (i === target) segment.classList.add('goal');
        segments.appendChild(segment);
      }
      segments.setAttribute('role', 'img');
      segments.setAttribute('aria-label', '等级 ' + now + '，目标 ' + target);
      meter.appendChild(segments);
      meter.appendChild(el('span', 'score', now + '/5 · 目标 ' + target));
      row.appendChild(meter);

      row.appendChild(el('div', 'label', LEVELS[now]));
      if (skill.note) row.appendChild(el('div', 'note', skill.note));
      panel.appendChild(row);
    });
    return panel;
  }

  function records(state, names) {
    var panel = el('section', 'panel');
    panel.appendChild(el('h2', '', '最近的问答'));
    var recent = list(state.records).slice(-RECENT_RECORDS).reverse();
    if (!recent.length) {
      panel.appendChild(el('p', 'empty', '还没有记录。问题在对话里问，这里只显示结果。'));
      return panel;
    }
    recent.forEach(function (record) {
      var verdict = VERDICT[record.verdict] || { text: '？', tone: 'plain' };
      var row = el('div', 'record');
      row.appendChild(el('span', 'chip ' + verdict.tone, verdict.text));
      row.appendChild(el('div', 'question', record.question || ''));
      if (record.misconception) {
        row.appendChild(el('div', 'misconception', '误解：' + record.misconception));
      }
      var meta = [names[record.subskill] || record.subskill || ''];
      if (record.unprompted) meta.push('无提示');
      var at = new Date(record.at);
      if (!isNaN(at)) meta.push(clock(at));
      row.appendChild(el('div', 'meta', meta.filter(Boolean).join(' · ')));
      panel.appendChild(row);
    });
    return panel;
  }

  function pages(title, items, names, emptyText) {
    var panel = el('section', 'panel');
    panel.appendChild(el('h2', '', title));
    var valid = list(items).filter(function (item) {
      return item && typeof item.file === 'string' && PAGE_LINK.test(item.file);
    });
    if (!valid.length) {
      panel.appendChild(el('p', 'empty', emptyText));
      return panel;
    }
    var ul = el('ul', 'links');
    valid.forEach(function (item) {
      var li = el('li');
      var link = el('a', '', item.title || item.file);
      link.href = item.file;
      li.appendChild(link);
      if (names[item.subskill]) li.appendChild(el('span', 'of', names[item.subskill]));
      ul.appendChild(li);
    });
    panel.appendChild(ul);
    return panel;
  }

  function statusbar(state) {
    var bar = el('footer', 'statusbar');
    var updated = new Date(state.updated_at);
    if (!isNaN(updated)) {
      var age = Date.now() - updated.getTime();
      bar.appendChild(el('p', '', '最后更新：' + clock(updated) + '（' + ago(age) + '）'));
      if (age > STALE_MS && state.status !== 'graduated') {
        bar.appendChild(el('p', 'stale', '超过 30 分钟没有更新，会话可能已结束。回到对话里说"继续学习"即可接着学。'));
      }
    }
    if (problem) bar.appendChild(el('p', 'alert', problem + '，页面显示的是上一次读到的内容。'));
    bar.appendChild(el('p', '', '本页只读，每 2 秒自动更新。提问和回答在你和 agent 的对话里进行。'));
    return bar;
  }

  function draw() {
    if (!shown) {
      root.replaceChildren(el('p', 'empty', problem || '正在读取进度……'));
      return;
    }
    var skills = list(shown.subskills);
    var names = {};
    skills.forEach(function (skill) { names[skill.id] = skill.name || skill.id; });

    var columns = el('div', 'columns');
    columns.appendChild(pages('讲解页', shown.lessons, names, '需要直接讲解时，讲解页会出现在这里。'));
    columns.appendChild(pages('速查页', shown.references, names, '某个子技能达标后，会生成一页速查。'));

    root.replaceChildren(
      header(shown, skills),
      skillMap(shown, skills),
      records(shown, names),
      columns,
      statusbar(shown)
    );
    document.title = (shown.topic || '学习') + ' · 进度';
  }

  function accept(state) {
    var json = JSON.stringify(state);
    var changed = json !== shownJson || problem !== '';
    problem = '';
    shown = state;
    shownJson = json;
    // Redraw on a change, and otherwise once a minute so "3 分钟前" stays true.
    if (changed || Date.now() - lastDraw > 60000) {
      draw();
      lastDraw = Date.now();
    }
  }

  function fail(message) {
    if (problem === message) return;
    problem = message;
    draw();
    lastDraw = Date.now();
  }

  var lastDraw = 0;

  function poll() {
    var script = document.createElement('script');
    window.LEARN_STATE = undefined;
    script.src = 'state.js?t=' + Date.now();
    script.onload = function () {
      script.remove();
      var state = window.LEARN_STATE;
      if (state && typeof state === 'object') accept(state);
      else fail('状态文件无法解析');
      setTimeout(poll, POLL_MS);
    };
    script.onerror = function () {
      script.remove();
      fail('读不到状态文件（服务可能已停止）');
      setTimeout(poll, POLL_MS);
    };
    document.head.appendChild(script);
  }

  draw();
  poll();
})();
