import requests
import openpyxl
import time

def get_examples(word, count=3):
    """Получает примеры использования слова из Free Dictionary API."""
    url = f"https://api.dictionaryapi.dev/api/v2/entries/en/{word.strip().lower()}"
    
    try:
        response = requests.get(url, timeout=10)
        if response.status_code != 200:
            return []
        
        data = response.json()
        examples = []
        
        # Перебираем все значения слова
        for meaning in data[0].get("meanings", []):
            for definition in meaning.get("definitions", []):
                example = definition.get("example")
                if example and example not in examples:
                    examples.append(example)
                    if len(examples) >= count:
                        return examples
        
        return examples
    
    except Exception as e:
        print(f"Ошибка API для '{word}': {e}")
        return []


def main():
    input_file = "words.xlsx"
    output_file = "words_with_examples.xlsx"
    
    print(f"Загрузка файла {input_file}...")
    wb = openpyxl.load_workbook(input_file)
    ws = wb.active
    
    # Добавляем заголовки в первую строку (если их еще нет)
    if ws.cell(row=1, column=2).value != "Example 1":
        ws.cell(row=1, column=2, value="Example 1")
        ws.cell(row=1, column=3, value="Example 2")
        ws.cell(row=1, column=4, value="Example 3")
    
    processed_count = 0  # Счетчик обработанных слов в текущем запуске
    save_interval = 100  # Интервал автосохранения
    
    print("Начинаю обработку...")
    
    # Обрабатываем каждую строку
    for row in range(2, ws.max_row + 1):
        word = ws.cell(row=row, column=1).value
        
        if not word:
            continue
        
        # Пропускаем, если примеры уже есть (позволяет возобновить работу после сбоя)
        if ws.cell(row=row, column=2).value:
            # Раскомментируйте строку ниже, если хотите видеть пропуски в консоли
            # print(f"[{row}] '{word}' — уже есть примеры, пропускаю")
            continue
        
        print(f"[{row}] Ищу примеры для '{word}'...", end=" ")

        try:
            examples = get_examples(word, count=3)
        except Exception as e:
            print(f"\nКритическая ошибка для '{word}': {e}")
            examples = []

        # Записываем примеры
        for i, example in enumerate(examples):
            ws.cell(row=row, column=2 + i, value=example)
        
        print(f"найдено {len(examples)} примеров")
        
        processed_count += 1
        
        # АВТОСОХРАНЕНИЕ каждые 100 слов
        if processed_count % save_interval == 0:
            print(f"\n💾 Автосохранение прогресса (обработано {processed_count} слов)...")
            wb.save(output_file)
            print("Сохранено успешно!\n")
        
        # Пауза, чтобы не превысить лимиты API и не получить бан по IP
        time.sleep(0.5)
    
    # Финальное сохранение (для оставшихся слов, если их меньше 100)
    print("\n💾 Финальное сохранение файла...")
    wb.save(output_file)
    print(f"Готово! Результат сохранён в {output_file}")
    print(f"Всего обработано новых слов в этом запуске: {processed_count}")


if __name__ == "__main__":
    main()