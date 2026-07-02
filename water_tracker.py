import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
from datetime import datetime
import threading
import time
import sys
import subprocess
import winreg
from plyer import notification
import pystray
from PIL import Image, ImageDraw
import schedule


class WaterTracker:
    def __init__(self, root):
        self.root = root
        self.root.title("Водный баланс")
        self.root.geometry("550x500")
        self.root.minsize(400, 450)
        self.root.resizable(False, False)

        # Путь к файлу данных
        self.data_file = "water_data.json"
        self.running = True
        self.hidden = False
        self.notification_enabled = True

        # Загрузка данных
        self.load_data()

        # Настройка автозапуска
        self.setup_autostart()

        # Запуск фоновых потоков
        self.start_background_threads()

        # Обработка закрытия окна
        self.root.protocol("WM_DELETE_WINDOW", self.hide_to_tray)

        # Проверка первого запуска
        if self.daily_goal == 0:
            self.show_first_run_setup()
        else:
            self.create_main_interface()

    def load_data(self):
        """Загрузка данных из файла"""
        if os.path.exists(self.data_file):
            try:
                with open(self.data_file, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.daily_goal = data.get('daily_goal', 0)
                    self.cups = data.get('cups', [])
                    self.today_water = data.get('today_water', 0)
                    self.last_date = data.get('last_date', '')
                    self.last_notification = data.get('last_notification', '')

                    # Сброс счетчика если новый день
                    today = datetime.now().strftime('%Y-%m-%d')
                    if self.last_date != today:
                        self.today_water = 0
                        self.last_date = today
            except:
                self.daily_goal = 0
                self.cups = []
                self.today_water = 0
                self.last_date = datetime.now().strftime('%Y-%m-%d')
                self.last_notification = ''
        else:
            self.daily_goal = 0
            self.cups = []
            self.today_water = 0
            self.last_date = datetime.now().strftime('%Y-%m-%d')
            self.last_notification = ''

    def save_data(self):
        """Сохранение данных в файл"""
        today = datetime.now().strftime('%Y-%m-%d')
        data = {
            'daily_goal': self.daily_goal,
            'cups': self.cups,
            'today_water': self.today_water,
            'last_date': today,
            'last_notification': self.last_notification
        }
        with open(self.data_file, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def setup_autostart(self):
        """Настройка автозапуска при старте системы"""
        try:
            # Путь к текущему скрипту
            script_path = os.path.abspath(sys.argv[0])

            # Открываем ключ автозагрузки
            key = winreg.OpenKey(
                winreg.HKEY_CURRENT_USER,
                r"Software\Microsoft\Windows\CurrentVersion\Run",
                0, winreg.KEY_SET_VALUE
            )

            # Добавляем приложение в автозагрузку
            winreg.SetValueEx(key, "WaterTracker", 0, winreg.REG_SZ, f'"{script_path}"')
            winreg.CloseKey(key)
            print("Автозапуск настроен")
        except Exception as e:
            print(f"Ошибка настройки автозапуска: {e}")

    def start_background_threads(self):
        """Запуск фоновых потоков"""
        # Поток для уведомлений
        self.notification_thread = threading.Thread(target=self.notification_worker, daemon=True)
        self.notification_thread.start()

        # Поток для проверки нового дня
        self.day_check_thread = threading.Thread(target=self.day_check_worker, daemon=True)
        self.day_check_thread.start()

    def notification_worker(self):
        """Фоновый поток для отправки уведомлений"""
        while self.running:
            try:
                now = datetime.now()

                # Проверяем, нужно ли отправить уведомление
                if self.notification_enabled and self.daily_goal > 0:
                    # Проверяем последнее уведомление
                    last_notif = datetime.strptime(self.last_notification,
                                                   '%Y-%m-%d %H:%M') if self.last_notification else None

                    # Отправляем уведомление каждый час, если не было за последний час
                    if not last_notif or (now - last_notif).total_seconds() >= 3600:
                        self.send_notification()
                        self.last_notification = now.strftime('%Y-%m-%d %H:%M')
                        self.save_data()

                # Проверяем каждый час
                time.sleep(3600)
            except Exception as e:
                print(f"Ошибка в потоке уведомлений: {e}")
                time.sleep(60)

    def day_check_worker(self):
        """Фоновый поток для проверки нового дня"""
        while self.running:
            try:
                today = datetime.now().strftime('%Y-%m-%d')
                if self.last_date != today:
                    self.today_water = 0
                    self.last_date = today
                    self.save_data()
                    # Обновляем интерфейс если он открыт
                    if not self.hidden:
                        self.root.after(0, self.update_ui)
                    # Отправляем уведомление о новом дне
                    self.send_notification("Новый день!", "Начинаем отсчет воды за сегодня! 💧")

                time.sleep(60)  # Проверяем каждую минуту
            except Exception as e:
                print(f"Ошибка в потоке проверки дня: {e}")
                time.sleep(60)

    def send_notification(self, title="Напоминание", message=""):
        """Отправка уведомления в центр уведомлений Windows"""
        try:
            from plyer import notification

            if not message:
                remaining = self.daily_goal - self.today_water
                if remaining > 0:
                    message = f"Вам осталось выпить {remaining} мл воды сегодня! 💧"
                    if self.today_water > 0:
                        message += f"\nУже выпито: {self.today_water} мл"
                else:
                    message = "Отлично! Вы выполнили дневную норму воды! 🌟"

            notification.notify(
                title=title,
                message=message,
                app_name="Водный баланс",
                timeout=10
            )
            print(f"Уведомление отправлено: {title}")
        except Exception as e:
            print(f"Ошибка отправки уведомления: {e}")

    def show_first_run_setup(self):
        """Окно первоначальной настройки"""
        setup_window = tk.Toplevel(self.root)
        setup_window.title("Первоначальная настройка")
        setup_window.geometry("450x280")
        setup_window.minsize(400, 250)
        setup_window.resizable(False, False)
        setup_window.transient(self.root)
        setup_window.grab_set()

        # Фон
        setup_window.configure(bg='#87CEEB')

        # Создаем фрейм для центрирования
        main_frame = tk.Frame(setup_window, bg='#87CEEB')
        main_frame.pack(fill=tk.BOTH, expand=True)

        # Заголовок
        title = tk.Label(main_frame, text="Добро пожаловать!",
                         font=('Arial', 18, 'bold'), bg='#87CEEB', fg='white')
        title.pack(pady=25)

        # Вопрос
        question = tk.Label(main_frame, text="Сколько воды (в мл) вы должны выпивать в день?",
                            bg='#87CEEB', fg='white', font=('Arial', 13))
        question.pack(pady=15)

        # Поле ввода
        frame = tk.Frame(main_frame, bg='#87CEEB')
        frame.pack(pady=15)

        entry = tk.Entry(frame, width=12, font=('Arial', 16), justify='center')
        entry.pack(side=tk.LEFT, padx=5)

        label_ml = tk.Label(frame, text="мл", bg='#87CEEB', fg='white', font=('Arial', 16, 'bold'))
        label_ml.pack(side=tk.LEFT)

        # Кнопка сохранения
        def save_goal():
            try:
                goal = int(entry.get())
                if goal <= 0:
                    messagebox.showerror("Ошибка", "Введите положительное число!")
                    return
                self.daily_goal = goal
                self.today_water = 0
                self.last_date = datetime.now().strftime('%Y-%m-%d')
                self.save_data()
                setup_window.destroy()
                self.create_main_interface()
                # Отправляем приветственное уведомление
                self.send_notification("Добро пожаловать!",
                                       f"Ваша дневная норма: {goal} мл воды! 💧\nБудем следить за вашим водным балансом!")
            except ValueError:
                messagebox.showerror("Ошибка", "Введите корректное число!")

        save_btn = tk.Button(main_frame, text="Сохранить и продолжить",
                             command=save_goal,
                             bg='#4CAF50', fg='white', font=('Arial', 14, 'bold'),
                             padx=30, pady=10, relief='raised', bd=3)
        save_btn.pack(pady=25)

        # Подсказка
        hint = tk.Label(main_frame, text="Например: 2000",
                        bg='#87CEEB', fg='white', font=('Arial', 10))
        hint.pack()

        # Фокус на поле ввода
        entry.focus_set()
        entry.bind('<Return>', lambda e: save_goal())

    def create_main_interface(self):
        """Создание основного интерфейса"""
        # Очищаем root если там уже есть что-то
        for widget in self.root.winfo_children():
            widget.destroy()

        # Создаем фрейм с фоном
        self.main_frame = tk.Frame(self.root, bg='#87CEEB')
        self.main_frame.pack(fill=tk.BOTH, expand=True)

        # Верхняя часть с заголовком
        self.top_frame = tk.Frame(self.main_frame, bg='#87CEEB')
        self.top_frame.pack(fill=tk.X, pady=10)

        # Кнопка настроек в правом верхнем углу
        self.settings_btn = tk.Button(self.top_frame, text="⚙", font=('Arial', 18),
                                      bg='#87CEEB', fg='white', bd=0,
                                      command=self.open_settings)
        self.settings_btn.pack(side=tk.RIGHT, padx=10)

        # Кнопка скрытия приложения
        self.hide_btn = tk.Button(self.top_frame, text="━", font=('Arial', 18),
                                  bg='#87CEEB', fg='white', bd=0,
                                  command=self.hide_to_tray)
        self.hide_btn.pack(side=tk.RIGHT, padx=5)

        # Заголовок
        self.title = tk.Label(self.top_frame, text="Мой водный баланс",
                              font=('Arial', 20, 'bold'), bg='#87CEEB', fg='white')
        self.title.pack(side=tk.TOP, pady=5)

        # Текущая дата
        today = datetime.now().strftime('%d.%m.%Y')
        self.date_label = tk.Label(self.main_frame, text=f"Сегодня: {today}",
                                   bg='#87CEEB', fg='white', font=('Arial', 11))
        self.date_label.pack(pady=5)

        # Фрейм для прогрессбара
        self.progress_frame = tk.Frame(self.main_frame, bg='white', padx=25, pady=25)
        self.progress_frame.pack(pady=20, padx=20, fill=tk.X)

        # Значения слева и справа
        self.left_label = tk.Label(self.progress_frame, text="0 мл",
                                   bg='white', font=('Arial', 13, 'bold'))
        self.left_label.pack(side=tk.LEFT)

        self.right_label = tk.Label(self.progress_frame, text=f"{self.daily_goal} мл",
                                    bg='white', font=('Arial', 13, 'bold'))
        self.right_label.pack(side=tk.RIGHT)

        # Прогрессбар
        self.progress = ttk.Progressbar(self.progress_frame, length=350, mode='determinate')
        self.progress.pack(pady=10, fill=tk.X)
        self.update_progress()

        # Текущее значение
        self.current_label = tk.Label(self.main_frame,
                                      text=f"Выпито: {self.today_water} мл из {self.daily_goal} мл",
                                      bg='#87CEEB', fg='white', font=('Arial', 13))
        self.current_label.pack(pady=10)

        # Кнопка "Выпил воду" - на всю ширину окна
        self.drink_btn = tk.Button(self.main_frame, text="💧 Выпил воду",
                                   command=self.drink_water,
                                   bg='#2196F3', fg='white', font=('Arial', 14, 'bold'),
                                   padx=20, pady=12, relief='raised', bd=2)
        self.drink_btn.pack(pady=15, padx=30, fill=tk.X)

        # Кнопка "Добавить кружку" - под кнопкой выпил
        self.add_cup_btn = tk.Button(self.main_frame, text="➕ Добавить кружку",
                                     command=self.add_cup,
                                     bg='#4CAF50', fg='white', font=('Arial', 12, 'bold'),
                                     padx=20, pady=10, relief='raised', bd=2)
        self.add_cup_btn.pack(pady=5, padx=30, fill=tk.X)

        # Метка с количеством кружек
        self.cups_label = tk.Label(self.main_frame, text="",
                                   bg='#87CEEB', fg='white', font=('Arial', 10))
        self.cups_label.pack(pady=5)

        # Обновляем интерфейс
        self.update_ui()

    def hide_to_tray(self):
        """Скрытие приложения в трей"""
        self.root.withdraw()
        self.hidden = True
        self.create_tray_icon()

    def create_tray_icon(self):
        """Создание иконки в трее"""
        # Создаем иконку (синий круг с каплей)
        icon_image = Image.new('RGB', (64, 64), color='#87CEEB')
        draw = ImageDraw.Draw(icon_image)
        draw.rectangle([0, 0, 64, 64], fill='#2196F3')
        draw.ellipse([12, 12, 52, 52], fill='#87CEEB')
        draw.ellipse([22, 20, 42, 44], fill='#2196F3')

        # Создаем меню трея
        menu = (
            pystray.MenuItem('Показать', self.show_from_tray),
            pystray.MenuItem('Выйти', self.quit_app),
        )

        self.tray_icon = pystray.Icon("water_tracker", icon_image, "Водный баланс", menu)
        self.tray_icon.run_detached()

    def show_from_tray(self):
        """Показать приложение из трея"""
        self.root.deiconify()
        self.hidden = False
        if hasattr(self, 'tray_icon'):
            self.tray_icon.stop()

    def quit_app(self):
        """Выход из приложения"""
        self.running = False
        if hasattr(self, 'tray_icon'):
            self.tray_icon.stop()
        self.root.quit()
        sys.exit()

    def on_window_close(self):
        """Обработка закрытия окна"""
        self.hide_to_tray()

    def update_progress(self):
        """Обновление прогрессбара"""
        if self.daily_goal > 0:
            progress = (self.today_water / self.daily_goal) * 100
            if progress > 100:
                progress = 100
            self.progress['value'] = progress

    def update_ui(self):
        """Обновление всех элементов интерфейса"""
        if not self.hidden:
            self.update_progress()
            self.current_label.config(text=f"Выпито: {self.today_water} мл из {self.daily_goal} мл")
            self.right_label.config(text=f"{self.daily_goal} мл")

            # Обновляем информацию о кружках
            if self.cups:
                cup_names = [f"{cup['name']} ({cup['volume']} мл)" for cup in self.cups]
                cups_text = "Доступные кружки: " + ", ".join(cup_names)
                self.cups_label.config(text=cups_text)
            else:
                self.cups_label.config(text="Нет добавленных кружек")

        self.save_data()

    def add_cup(self):
        """Добавление новой кружки"""
        dialog = tk.Toplevel(self.root)
        dialog.title("Добавить кружку")
        dialog.geometry("380x300")
        dialog.minsize(350, 300)
        dialog.resizable(False, False)
        dialog.configure(bg='#87CEEB')
        dialog.transient(self.root)
        dialog.grab_set()

        main_frame = tk.Frame(dialog, bg='#87CEEB')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        # Название
        tk.Label(main_frame, text="Название кружки:", bg='#87CEEB', fg='white',
                 font=('Arial', 13)).pack(pady=12)
        name_entry = tk.Entry(main_frame, font=('Arial', 13), width=25)
        name_entry.pack(pady=5, fill=tk.X)

        # Объем
        tk.Label(main_frame, text="Объем (в мл):", bg='#87CEEB', fg='white',
                 font=('Arial', 13)).pack(pady=12)
        volume_entry = tk.Entry(main_frame, font=('Arial', 13), width=25)
        volume_entry.pack(pady=5, fill=tk.X)

        def save_cup():
            name = name_entry.get().strip()
            try:
                volume = int(volume_entry.get())
                if not name:
                    messagebox.showerror("Ошибка", "Введите название кружки!")
                    return
                if volume <= 0:
                    messagebox.showerror("Ошибка", "Объем должен быть положительным числом!")
                    return

                self.cups.append({'name': name, 'volume': volume})
                self.save_data()
                self.update_ui()
                dialog.destroy()
                messagebox.showinfo("Успех", f"Кружка '{name}' добавлена!")
            except ValueError:
                messagebox.showerror("Ошибка", "Введите корректный объем!")

        btn_frame = tk.Frame(main_frame, bg='#87CEEB')
        btn_frame.pack(pady=15)

        tk.Button(btn_frame, text="Сохранить", command=save_cup,
                  bg='#4CAF50', fg='white', font=('Arial', 13, 'bold'),
                  padx=25, pady=8).pack(side=tk.LEFT, padx=5)

        tk.Button(btn_frame, text="Отмена", command=dialog.destroy,
                  bg='#f44336', fg='white', font=('Arial', 13, 'bold'),
                  padx=25, pady=8).pack(side=tk.LEFT, padx=5)

        name_entry.focus_set()
        name_entry.bind('<Return>', lambda e: volume_entry.focus_set())
        volume_entry.bind('<Return>', lambda e: save_cup())

    def drink_water(self):
        """Добавление выпитой воды"""
        if not self.cups:
            messagebox.showwarning("Внимание", "Сначала добавьте кружку!\n\nНажмите кнопку 'Добавить кружку'")
            return

        # Создаем диалог выбора кружки
        dialog = tk.Toplevel(self.root)
        dialog.title("Выпить воду")
        dialog.geometry("350x230")
        dialog.minsize(300, 180)
        dialog.resizable(False, False)
        dialog.configure(bg='#87CEEB')
        dialog.transient(self.root)
        dialog.grab_set()

        main_frame = tk.Frame(dialog, bg='#87CEEB')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        tk.Label(main_frame, text="Выберите кружку:", bg='#87CEEB', fg='white',
                 font=('Arial', 13)).pack(pady=20)

        # Комбобокс для выбора кружки
        cup_var = tk.StringVar()
        cup_names = [f"{cup['name']} - {cup['volume']} мл" for cup in self.cups]
        cup_combo = ttk.Combobox(main_frame, textvariable=cup_var,
                                 values=cup_names, state='readonly',
                                 font=('Arial', 12), width=25)
        cup_combo.pack(pady=10, fill=tk.X)
        if cup_names:
            cup_combo.set(cup_names[0])

        def confirm_drink():
            selected = cup_var.get()
            if not selected:
                messagebox.showwarning("Внимание", "Выберите кружку!")
                return

            # Находим объем выбранной кружки
            for cup in self.cups:
                cup_str = f"{cup['name']} - {cup['volume']} мл"
                if cup_str == selected:
                    self.today_water += cup['volume']
                    if self.today_water >= self.daily_goal:
                        if self.today_water == self.daily_goal:
                            messagebox.showinfo("Поздравляю!", "Вы выполнили дневную норму! 🎉")
                        else:
                            messagebox.showinfo("Отлично!", "Вы превысили дневную норму! 🌟")
                    self.update_ui()
                    dialog.destroy()
                    break

        btn_frame = tk.Frame(main_frame, bg='#87CEEB')
        btn_frame.pack(pady=20)

        tk.Button(btn_frame, text="Выпить", command=confirm_drink,
                  bg='#2196F3', fg='white', font=('Arial', 12, 'bold'),
                  padx=25, pady=8).pack(side=tk.LEFT, padx=5)

        tk.Button(btn_frame, text="Отмена", command=dialog.destroy,
                  bg='#f44336', fg='white', font=('Arial', 12, 'bold'),
                  padx=25, pady=8).pack(side=tk.LEFT, padx=5)

    def open_settings(self):
        """Открытие окна настроек"""
        settings_window = tk.Toplevel(self.root)
        settings_window.title("Настройки")
        settings_window.geometry("450x600")
        settings_window.minsize(380, 350)
        settings_window.resizable(False, False)
        settings_window.configure(bg='#87CEEB')
        settings_window.transient(self.root)
        settings_window.grab_set()

        main_frame = tk.Frame(settings_window, bg='#87CEEB')
        main_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=20)

        # Заголовок
        tk.Label(main_frame, text="Настройки",
                 bg='#87CEEB', fg='white', font=('Arial', 16, 'bold')).pack(pady=10)

        # Разделитель
        separator = ttk.Separator(main_frame, orient='horizontal')
        separator.pack(fill=tk.X, pady=10)

        # Дневная норма
        tk.Label(main_frame, text="Дневная норма воды (мл):",
                 bg='#87CEEB', fg='white', font=('Arial', 13)).pack(pady=10)

        entry = tk.Entry(main_frame, font=('Arial', 15), width=15, justify='center')
        entry.insert(0, str(self.daily_goal))
        entry.pack(pady=5, fill=tk.X)

        # Кнопка сохранения нормы
        def save_settings():
            try:
                new_goal = int(entry.get())
                if new_goal <= 0:
                    messagebox.showerror("Ошибка", "Введите положительное число!")
                    return
                self.daily_goal = new_goal
                self.save_data()
                self.update_ui()
                messagebox.showinfo("Успех", "Настройки сохранены!")
            except ValueError:
                messagebox.showerror("Ошибка", "Введите корректное число!")

        tk.Button(main_frame, text="Сохранить норму", command=save_settings,
                  bg='#4CAF50', fg='white', font=('Arial', 12, 'bold'),
                  padx=20, pady=8).pack(pady=10, fill=tk.X)

        # Разделитель
        separator2 = ttk.Separator(main_frame, orient='horizontal')
        separator2.pack(fill=tk.X, pady=10)

        # Включение/отключение уведомлений
        notification_var = tk.BooleanVar(value=self.notification_enabled)

        tk.Label(main_frame, text="Уведомления:",
                 bg='#87CEEB', fg='white', font=('Arial', 13)).pack(pady=5)

        def toggle_notifications():
            self.notification_enabled = notification_var.get()
            self.save_data()

        notification_check = tk.Checkbutton(main_frame,
                                            text="Включить уведомления (каждый час)",
                                            variable=notification_var,
                                            command=toggle_notifications,
                                            bg='#87CEEB', fg='white',
                                            selectcolor='#87CEEB',
                                            font=('Arial', 11))
        notification_check.pack(pady=5)

        # Разделитель
        separator3 = ttk.Separator(main_frame, orient='horizontal')
        separator3.pack(fill=tk.X, pady=10)

        # Кнопка сброса сегодняшнего объема
        def reset_today():
            if messagebox.askyesno("Подтверждение",
                                   "Вы уверены, что хотите обнулить счетчик воды за сегодня?\n\n"
                                   f"Текущее значение: {self.today_water} мл"):
                self.today_water = 0
                self.save_data()
                self.update_ui()
                messagebox.showinfo("Успех", "Счетчик за сегодня обнулен!")
                settings_window.destroy()

        tk.Label(main_frame, text="Сброс данных за сегодня:",
                 bg='#87CEEB', fg='white', font=('Arial', 13)).pack(pady=5)

        tk.Button(main_frame, text="🔄 Сбросить сегодняшний объем",
                  command=reset_today,
                  bg='#FF9800', fg='white', font=('Arial', 12, 'bold'),
                  padx=20, pady=8).pack(pady=10, fill=tk.X)

        # Разделитель
        separator4 = ttk.Separator(main_frame, orient='horizontal')
        separator4.pack(fill=tk.X, pady=10)

        # Кнопка закрытия
        tk.Button(main_frame, text="✕ Закрыть",
                  command=settings_window.destroy,
                  bg='#f44336', fg='white', font=('Arial', 12, 'bold'),
                  padx=20, pady=8).pack(pady=10, fill=tk.X)

        # Фокус на поле ввода
        entry.focus_set()
        entry.select_range(0, tk.END)
        entry.bind('<Return>', lambda e: save_settings())


if __name__ == "__main__":
    # Проверяем установленные библиотеки
    try:
        import pystray
        from plyer import notification
        from PIL import Image, ImageDraw
    except ImportError:
        print("Устанавливаем необходимые библиотеки...")
        subprocess.check_call([sys.executable, "-m", "pip", "install", "pystray", "plyer", "Pillow"])
        import pystray
        from plyer import notification
        from PIL import Image, ImageDraw

    root = tk.Tk()
    app = WaterTracker(root)
    root.mainloop()