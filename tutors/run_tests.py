# Запуск автотестов: python run_tests.py
# Результат: reports/report.html (протокол «ожидалось / получено») и reports/report.xml (JUnit)
import sys
import pytest

if __name__ == "__main__":
    sys.exit(pytest.main(["-v", "--junitxml=reports/report.xml"]))
