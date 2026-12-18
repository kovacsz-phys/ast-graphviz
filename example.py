import math





def analyse_data(values: list[float], threshold: float = 10.0):



    numbers = list(values)

    count = len(numbers)



    if count == 0:

        return None



    total = sum(numbers)

    average = total / count



    minimum = min(numbers)

    maximum = max(numbers)



    result = {

        "average": average,

        "minimum": minimum,

        "maximum": maximum,

    }



    if average > threshold:

        result["status"] = "High"

    else:

        result["status"] = "Normal"



    return result





def process_string(text: str):



    words = text.split()

    word_count = len(words)



    uppercase = text.upper()



    return {

        "words": words,

        "count": word_count,

        "uppercase": uppercase,

    }





def calculate_statistics(data):



    squared = [x ** 2 for x in data]



    variance = (

        sum(squared) / len(squared)

        - (sum(data) / len(data)) ** 2

    )



    standard_deviation = math.sqrt(variance)



    return standard_deviation





def classify_values(values):



    positive = []

    negative = []

    zero = []



    for value in values:



        if value > 0:

            positive.append(value)



        elif value < 0:

            negative.append(value)



        else:

            zero.append(value)



    return {

        "positive": positive,

        "negative": negative,

        "zero": zero,

    }

    

def calculate_factorial(n):



    result = 1



    while n > 1:

        result *= n

        n -= 1



    return result





def calculate_sum(values):



    total = 0



    for value in values:

        total += value



    return total





def process_values(values):



    total = 0



    for value in values:



        if value < 0:

            continue



        if value == 100:

            break



        total += value



    return total

def process_file(filename):
    file = None

    try:
        file = open(filename, "r")
        content = file.read()

    except FileNotFoundError:
        print("File not found")
        raise

    else:
        print("File processed successfully")

    finally:
        if file is not None:
            file.close()

        print("Processing finished")

    return content
