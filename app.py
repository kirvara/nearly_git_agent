def calculate_average(numbers):
    total = 0
    for n in numbers:
        total += n
    return total / len(numbers)

if __name__ == "__main__":
    data = [10, 20, 30, 40, 50]
    print(f"Average: {calculate_average(data)}")
    # А теперь проверим на пустом списке
    print(f"Average of empty: {calculate_average([])}")
