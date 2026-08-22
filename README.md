# LACT Web UI

Веб-интерфейс для [LACT](https://github.com/ilya-zlobintsev/LACT) (Linux GPU Configuration And Monitoring Tool). Позволяет мониторить и настраивать видеокарты NVIDIA (RTX 3090 и др.) из браузера по локальной сети — без установки LACT GUI на клиенте.

📊 Результаты бенчмарка см. в [BENCH-RESULT.md](BENCH-RESULT.md).

## Возможности

- **Мониторинг**: карточки показателей и графики за последние ~5 минут (температуры GPU / VRAM / Hotspot, мощность, частота ядра, вентилятор).
- **Информация** о GPU (память, драйвер, лимиты и т.д.).
- **Разгон**: ограничение мощности (TDP), мин./макс. частоты ядра и памяти, voltage boost, PowerMizer.
- **V/F-кривая (NVIDIA)**: редактирование кривой перетаскиванием точек на графике:
  - «Плоско вправо» — при перетаскивании точки все точки справа выравниваются по ней (удобно для андервольтинга);
  - «Сдвиг всей кривой» — сдвинуть все точки на N МГц (аналог offset по p-state);
  - «Сбросить к базовой» — вернуть стоковую кривую;
  - подсказка с текущими значениями точки (мВ · МГц · база).
- **Термоконтроль**: управление вентилятором (кривая/фиксированная скорость).
- **Профили**: активация, создание, удаление, авто-переключение.
- **«Ко всем GPU»**: чекбокс в шапке — применять настройки сразу ко всем GPU NVIDIA (по умолчанию включён).
- Подтверждение изменений с таймером отката (как в нативном LACT).

## Архитектура

```
Браузер ──HTTP──▶ lact_web.py (Python) ──TCP JSON API──▶ lactd (демон LACT)
                    :8080                                  :12853
```

- `lact_web.py` — HTTP-мост: отдаёт `index.html` и проксирует POST `/api` в JSON API демона LACT по TCP.
- `index.html` — весь фронтенд (без сборки, один файл).

## Требования

- Linux-сервер с GPU NVIDIA, установленным [LACT](https://github.com/ilya-zlobintsev/LACT).
- Включённый TCP API демона в `/etc/lact/config.yaml`:

```yaml
daemon:
  tcp_listen_address: 0.0.0.0:12853
```

## Установка

```bash
# файлы в одну папку
mkdir -p /opt/lact-web
cp lact_web.py index.html /opt/lact-web/

# сервис systemd
cat > /etc/systemd/system/lact-web.service <<'EOF'
[Unit]
Description=LACT Web UI bridge
After=lactd.service

[Service]
ExecStart=/usr/bin/python3 /opt/lact-web/lact_web.py
EnvironmentFile=/etc/lact-web.env
Restart=on-failure
User=root

[Install]
WantedBy=multi-user.target
EOF

# настройки
cat > /etc/lact-web.env <<'EOF'
LACTWEB_BIND=0.0.0.0
LACTWEB_PORT=8080
LACTWEB_USER=admin
LACTWEB_PASS=your-password
LACTWEB_AUTH=1
EOF

systemctl daemon-reload
systemctl enable --now lact-web
```

Откройте `http://<сервер>:8080`.

## Переменные окружения

| Переменная | Значение по умолчанию | Описание |
|---|---|---|
| `LACT_HOST` | `127.0.0.1` | Адрес демона LACT |
| `LACT_PORT` | `12853` | TCP-порт JSON API LACT |
| `LACTWEB_BIND` | `0.0.0.0` | Адрес HTTP-интерфейса |
| `LACTWEB_PORT` | `8080` | Порт HTTP-интерфейса |
| `LACTWEB_USER` | `admin` | Логин (Basic Auth) |
| `LACTWEB_PASS` | — | Пароль (Basic Auth) |
| `LACTWEB_AUTH` | `1` | Включить авторизацию (`0` — отключить) |

> Если `LACTWEB_AUTH=0`, мост не требует пароля — используйте только в доверенной сети.

## Андервольтинг через V/F-кривую

1. Откройте вкладку **«V/F-кривая»**.
2. Нажмите **«Сдвиг всей кривой»** на `-200` (эквивалент offset по GPU) — кривая опустится на 200 МГц.
3. Потяните точку на нужном вольтаже (например 900 мВ) до желаемой частоты — с «Плоско вправо» вся кривая справа выровняется по ней.
4. Нажмите **«Применить кривую»** → **«Подтвердить»**.

⚠️ Не занижайте вольтаж слишком агрессивно: нестабильная кривая (например 850 мВ → 1950 МГц на RTX 3090) может вызывать сбои GPU (ошибки `Xid` в ядре) и краши CUDA-приложений. Проверяйте стабильность под нагрузкой.

## Лицензия

MIT