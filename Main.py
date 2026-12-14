import telebot
import pandas as pd
import matplotlib.pyplot as plt
import io
from datetime import datetime, timedelta

# --- ВСТАВЬТЕ СЮДА ВАШ ТОКЕН ОТ @BotFather ---
BOT_TOKEN = "9274631449:AAGiIyjg_M0153piW67lbigYozlCTpdxFx0"
bot = telebot.TeleBot(BOT_TOKEN, parse_mode="Markdown")

class Mortgage:
    def __init__(self, principal, annual_rate, term_years, start_date):
        self.principal = principal
        self.annual_rate = annual_rate
        self.monthly_rate = annual_rate / 100 / 12
        self.term_months = term_years * 12
        self.start_date = datetime.strptime(start_date, '%Y-%m-%d')
        
    def calculate_monthly_payment(self):
        if self.monthly_rate == 0:
            return self.principal / self.term_months
        payment = self.principal * (self.monthly_rate * (1 + self.monthly_rate)**self.term_months) / ((1 + self.monthly_rate)**self.term_months - 1)
        return payment
    
    def generate_schedule_with_early_payments(self, early_payments, reduction_type='term'):
        payment = self.calculate_monthly_payment()
        schedule = []
        balance = self.principal
        current_payment = payment
        month = 0
        early_dict = {ep[0]: ep[1] for ep in early_payments}
        
        while balance > 0 and month < self.term_months * 2:
            month += 1
            interest_payment = balance * self.monthly_rate
            principal_payment = current_payment - interest_payment
            early_payment = early_dict.get(month, 0)
            
            if reduction_type == 'term':
                total_principal = principal_payment + early_payment
                balance -= total_principal
            else:
                balance -= principal_payment
                if early_payment > 0:
                    balance -= early_payment
                    remaining_months = self.term_months - month
                    if remaining_months > 0 and balance > 0:
                        current_payment = balance * (self.monthly_rate * (1 + self.monthly_rate)**remaining_months) / ((1 + self.monthly_rate)**remaining_months - 1)
            
            if balance < 0: balance = 0
            payment_date = self.start_date + timedelta(days=30 * month)
            
            schedule.append({
                'Месяц': month, 'Платеж': round(current_payment, 2),
                'Досрочное': round(early_payment, 2), 'Проценты': round(interest_payment, 2), 'Остаток': round(balance, 2)
            })
            if balance == 0: break
        return pd.DataFrame(schedule)

    def compare_scenarios(self, early_payments):
        base_schedule = self.generate_schedule_with_early_payments([], 'term')
        term_schedule = self.generate_schedule_with_early_payments(early_payments, 'term')
        payment_schedule = self.generate_schedule_with_early_payments(early_payments, 'payment')
        
        return {
            'Без досрочных': {'total_paid': base_schedule['Платеж'].sum(), 'total_interest': base_schedule['Проценты'].sum(), 'term_months': len(base_schedule)},
            'Сокращение срока': {'total_paid': term_schedule['Платеж'].sum() + term_schedule['Досрочное'].sum(), 'total_interest': term_schedule['Проценты'].sum(), 'term_months': len(term_schedule)},
            'Сокращение платежа': {'total_paid': payment_schedule['Платеж'].sum() + payment_schedule['Досрочное'].sum(), 'total_interest': payment_schedule['Проценты'].sum(), 'term_months': len(payment_schedule)}
        }

def generate_plot(mortgage, early_payments):
    base = mortgage.generate_schedule_with_early_payments([], 'term')
    term = mortgage.generate_schedule_with_early_payments(early_payments, 'term')
    payment = mortgage.generate_schedule_with_early_payments(early_payments, 'payment')
    
    plt.figure(figsize=(8, 5))
    plt.plot(base['Месяц'], base['Остаток'], label='Без досрочных', linewidth=2)
    plt.plot(term['Месяц'], term['Остаток'], label='Сокр. срока', linestyle='--')
    plt.plot(payment['Месяц'], payment['Остаток'], label='Сокр. платежа', linestyle='-.')
    plt.xlabel('Месяц')
    plt.ylabel('Остаток долга (руб.)')
    plt.title('Динамика остатка долга')
    plt.legend()
    plt.grid(True, alpha=0.3)
    plt.tight_layout()
    
    buf = io.BytesIO()
    plt.savefig(buf, format='png', dpi=150)
    buf.seek(0)
    plt.close()
    return buf

@bot.message_handler(commands=['start'])
def send_welcome(message):
    text = (
        "🏠 *Привет, Кирилл!* Это твой персональный анализатор ипотеки.\n\n"
        "Нажми /calc, чтобы увидеть расчет и график."
    )
    bot.reply_to(message, text)

@bot.message_handler(commands=['calc'])
def calc_mortgage(message):
    bot.send_chat_action(message.chat.id, 'upload_photo')
    
    mortgage = Mortgage(principal=5000000, annual_rate=12.0, term_years=20, start_date='2024-01-01')
    early_payments = [(12, 100000), (24, 150000)]
    
    scenarios = mortgage.compare_scenarios(early_payments)
    
    base_int = scenarios['Без досрочных']['total_interest']
    term_int = scenarios['Сокращение срока']['total_interest']
    pay_int = scenarios['Сокращение платежа']['total_interest']
    
    text = (
        f"💰 *Ежемесячный платеж:* {mortgage.calculate_monthly_payment():,.0f} ₽\n\n"
        f"📉 *Сокращение СРОКА:*\n"
        f"  Срок: {scenarios['Сокращение срока']['term_months']/12:.1f} лет\n"
        f"  Экономия на %: {base_int - term_int:,.0f} ₽\n\n"
        f"📉 *Сокращение ПЛАТЕЖА:*\n"
        f"  Новый платеж: ~{scenarios['Сокращение платежа']['total_paid']/scenarios['Сокращение платежа']['term_months']:,.0f} ₽\n"
        f"  Экономия на %: {base_int - pay_int:,.0f} ₽"
    )
    
    img_buf = generate_plot(mortgage, early_payments)
    bot.send_photo(message.chat.id, img_buf, caption=text)

print("Бот запущен...")
bot.polling(none_stop=True)
