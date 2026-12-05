const el = id => document.getElementById(id);
const button = el("toggle");
let recording;
button.onclick = async () => {
  button.disabled = true;
  if (recording) {
    el("status").textContent = "Завершение…";
    recording.port.postMessage("stop");
    return;
  }
  let stream, context, socket, pending = 0, speechAt, measured = false, done = false;
  function cleanup(message) {
    if (done) return;
    done = true;
    recording = undefined;
    stream?.getTracks().forEach(track => track.stop());
    if (context) void context.close();
    if (socket && socket.readyState < 2) socket.close();
    button.disabled = false;
    button.textContent = "Начать запись";
    el("status").textContent = message;
  }
  try {
    el("status").textContent = "Подключение…";
    context = new AudioContext({sampleRate: 16000});
    await context.resume();
    stream = await navigator.mediaDevices.getUserMedia({audio: {channelCount: 1}});
    await context.audioWorklet.addModule("/capture.js");
    const source = context.createMediaStreamSource(stream);
    const node = new AudioWorkletNode(context, "pcm-capture", {channelCount: 1, channelCountMode: "explicit"});
    socket = new WebSocket((location.protocol === "https:" ? "wss://" : "ws://") + location.host + "/audio/transcribe");
    socket.onclose = e => cleanup(e.code === 1011 ? "Модель недоступна. Проверьте настройки сервера." : "Соединение прервано.");
    socket.onerror = () => cleanup("Ошибка соединения.");
    socket.onmessage = ({data}) => {
      const m = JSON.parse(data);
      if (m.type === "ready") {
        el("final").textContent = el("partial").textContent = "";
        el("metric").textContent = "До первых слов —";
        source.connect(node).connect(context.destination);
        recording = node;
        button.textContent = "Остановить";
        button.disabled = false;
        el("status").textContent = "Идёт запись";
        return;
      }
      if (m.type !== "done") pending--;
      if (!measured && m.text && speechAt !== undefined) {
        measured = true;
        el("metric").textContent = "До первых слов ≈ " + Math.round(performance.now() - speechAt) + " мс";
      }
      el("partial").textContent = m.type === "partial" ? m.text : "";
      if (m.type !== "partial" && m.text) el("final").append(document.createTextNode(m.text + "\n"));
      if (m.type === "done") cleanup("Готово");
    };
    node.port.onmessage = ({data}) => {
      if (done || socket.readyState !== WebSocket.OPEN) return;
      if (data === "stop") { socket.send("stop"); return; }
      if (pending >= 20) { cleanup("Распознавание отстаёт на 2 секунды. Запустите запись заново."); return; }
      const samples = new Int16Array(data);
      if (speechAt === undefined) {
        const first = samples.findIndex(x => Math.abs(x) > 900);
        if (first >= 0) speechAt = performance.now() - (samples.length - first) / 16;
      }
      socket.send(data);
      pending++;
    };
  } catch (e) {
    cleanup(e.name === "NotAllowedError" ? "Разрешите доступ к микрофону." : "Не удалось начать запись. Проверьте микрофон и доступ через localhost или HTTPS.");
  }
};
