MAX_INPUT = 1_000_000


def validate_number(number):
    if type(number) is not int or not 1 <= number <= MAX_INPUT:
        raise ValueError(f"number must be between 1 and {MAX_INPUT}")


def square(number):
    validate_number(number)
    return number * number
