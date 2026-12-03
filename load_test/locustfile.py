"""
Locust Load Test for Sherik Backend
5 ta asosiy endpoint uchun 50 foydalanuvchi yuklama test
"""

from locust import HttpUser, task, between, events
import random
import string
import json
from datetime import datetime

# Global variables for test data
access_token = None
user_id = None
listing_id = None
test_start_time = None
test_results = {
    'total_requests': 0,
    'successful_requests': 0,
    'failed_requests': 0,
    'response_times': [],
    'endpoints': {}
}


@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    """Test boshlanishida chaqiriladi"""
    global test_start_time
    test_start_time = datetime.now()
    print(f"\n{'='*60}")
    print(f"🚀 Locust Load Test Boshlandi: {test_start_time}")
    print(f"{'='*60}\n")


@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """Test tugaganda chaqiriladi"""
    end_time = datetime.now()
    duration = (end_time - test_start_time).total_seconds()
    
    print(f"\n{'='*60}")
    print(f"✅ Locust Load Test Tugadi: {end_time}")
    print(f"{'='*60}")
    print(f"⏱️  Jami vaqt: {duration:.2f} soniya")
    print(f"📊 Jami so'rovlar: {test_results['total_requests']}")
    print(f"✅ Muvaffaqiyatli: {test_results['successful_requests']}")
    print(f"❌ Qilmoqda: {test_results['failed_requests']}")
    
    if test_results['total_requests'] > 0:
        success_rate = (test_results['successful_requests'] / test_results['total_requests']) * 100
        print(f"📈 Muvaffaqiyat foizи: {success_rate:.1f}%")
    
    if test_results['response_times']:
        avg_response = sum(test_results['response_times']) / len(test_results['response_times'])
        print(f"⏰ O'rtacha javob vaqti: {avg_response:.2f} ms")
    
    print(f"\n📍 Endpoint Statistikasi:")
    for endpoint, stats in test_results['endpoints'].items():
        print(f"  {endpoint}: {stats['count']} so'rov, "
              f"o'rtacha {stats['avg_time']:.2f}ms, "
              f"success rate {stats['success_rate']:.1f}%")
    
    print(f"{'='*60}\n")


def track_response(response, endpoint_name):
    """Response va metrikalarni kuzatish"""
    global test_results
    
    test_results['total_requests'] += 1
    response_time = response.elapsed.total_seconds() * 1000
    test_results['response_times'].append(response_time)
    
    if response.status_code in [200, 201, 204]:
        test_results['successful_requests'] += 1
        success = True
    else:
        test_results['failed_requests'] += 1
        success = False
    
    # Endpoint statistikasini yangilash
    if endpoint_name not in test_results['endpoints']:
        test_results['endpoints'][endpoint_name] = {
            'count': 0,
            'successful': 0,
            'total_time': 0,
            'avg_time': 0,
            'success_rate': 0
        }
    
    stats = test_results['endpoints'][endpoint_name]
    stats['count'] += 1
    stats['total_time'] += response_time
    stats['avg_time'] = stats['total_time'] / stats['count']
    
    if success:
        stats['successful'] += 1
    
    stats['success_rate'] = (stats['successful'] / stats['count']) * 100


def generate_random_string(length=10):
    """Random string yaratish"""
    return ''.join(random.choices(string.ascii_lowercase + string.digits, k=length))


class SherikBackendUser(HttpUser):
    """
    Sherik Backend Load Test User
    
    5 ta asosiy endpoint:
    1. POST /api/v1/auth/register/ - Ro'yxatdan o'tish
    2. POST /api/v1/auth/login/ - Kirish
    3. GET /api/v1/listings/ - E'lonlar ro'yxatini ko'rish
    4. POST /api/v1/listings/ - Yangi e'lon yaratish
    5. GET /api/v1/listings/{id}/ - E'lonning tafsilotlarini ko'rish
    """
    
    wait_time = between(1, 3)  # 1-3 soniya kutish
    
    def on_start(self):
        """Har bir user boshlanishida chaqiriladi"""
        global access_token, user_id
        
        # Foydalanuvchi ro'yxatdan o'tish
        email = f"loadtest_{generate_random_string()}@test.uz"
        password = "TestPassword123!"
        
        register_data = {
            "email": email,
            "password": password,
            "password_confirm": password,
            "first_name": f"TestUser_{generate_random_string(5)}",
            "last_name": "LoadTest",
            "phone_number": "+9989001112233",
            "city_id": 1,
            "gender": "male",
            "birth_year": 2000,
            "role": "student",
            "telegram_username": f"testuser_{generate_random_string(5)}"
        }
        
        with self.client.post(
            "/api/v1/auth/register/",
            json=register_data,
            catch_response=True,
            name="Register User"
        ) as response:
            if response.status_code == 201:
                track_response(response, "POST /api/v1/auth/register/")
                data = response.json()
                access_token = data.get('access')
                user_id = data.get('user', {}).get('id')
            else:
                # Agar ro'yxatdan o'tish qilmasa, login qilish
                self.login_existing_user(email, password)
    
    def login_existing_user(self, email, password):
        """Mavjud foydalanuvchi bilan login"""
        global access_token, user_id
        
        login_data = {
            "email": email,
            "password": password
        }
        
        with self.client.post(
            "/api/v1/auth/login/",
            json=login_data,
            catch_response=True,
            name="Login User"
        ) as response:
            if response.status_code == 200:
                track_response(response, "POST /api/v1/auth/login/")
                data = response.json()
                access_token = data.get('access')
                user_id = data.get('user', {}).get('id')
    
    @task(1)
    def get_listings(self):
        """TASK 1: E'lonlar ro'yxatini ko'rish (GET)"""
        with self.client.get(
            "/api/v1/listings/?page=1&page_size=10",
            headers={"Authorization": f"Bearer {access_token}"} if access_token else {},
            catch_response=True,
            name="GET /api/v1/listings/"
        ) as response:
            if response.status_code == 200:
                track_response(response, "GET /api/v1/listings/")
                data = response.json()
                # Birinchi e'lonning ID'sini olish
                if data.get('results') and len(data['results']) > 0:
                    global listing_id
                    listing_id = data['results'][0]['id']
            else:
                track_response(response, "GET /api/v1/listings/")
    
    @task(2)
    def create_listing(self):
        """TASK 2: Yangi e'lon yaratish (POST)"""
        if not access_token:
            return
        
        listing_data = {
            "title": f"Test E'lon {generate_random_string(5)}",
            "description": "Bu test e'lonidir. Lokust load test orqali yaratildi.",
            "listing_type": "have_room",
            "city_id": 1,
            "price": random.randint(500000, 2000000),
            "capacity": random.randint(1, 3),
            "gender_preference": random.choice(["male", "female", "any"]),
            "amenities": random.choice([[], ["wifi"], ["wifi", "parking"], ["wifi", "parking", "kitchen"]]),
            "near_subway": random.choice([True, False]),
            "nearby_universities": random.choice([True, False])
        }
        
        with self.client.post(
            "/api/v1/listings/",
            json=listing_data,
            headers={"Authorization": f"Bearer {access_token}"},
            catch_response=True,
            name="POST /api/v1/listings/"
        ) as response:
            if response.status_code in [201, 400]:  # 400 ham ok, validation error bo'lishi mumkin
                track_response(response, "POST /api/v1/listings/")
                if response.status_code == 201:
                    data = response.json()
                    global listing_id
                    listing_id = data.get('id', listing_id)
            else:
                track_response(response, "POST /api/v1/listings/")
    
    @task(3)
    def get_listing_detail(self):
        """TASK 3: E'lonning tafsilotlarini ko'rish (GET by ID)"""
        if not listing_id:
            # Avval listing ro'yxatini olish
            self.get_listings()
            if not listing_id:
                return
        
        with self.client.get(
            f"/api/v1/listings/{listing_id}/",
            headers={"Authorization": f"Bearer {access_token}"} if access_token else {},
            catch_response=True,
            name=f"GET /api/v1/listings/{{id}}/"
        ) as response:
            if response.status_code == 200:
                track_response(response, "GET /api/v1/listings/{id}/")
            else:
                track_response(response, "GET /api/v1/listings/{id}/")
    
    @task(1)
    def add_to_favorites(self):
        """TASK 4: E'lonni sevimligga qo'shish (POST)"""
        if not access_token or not listing_id:
            return
        
        with self.client.post(
            f"/api/v1/favorites/add/",
            json={"listing_id": listing_id},
            headers={"Authorization": f"Bearer {access_token}"},
            catch_response=True,
            name="POST /api/v1/favorites/add/"
        ) as response:
            if response.status_code in [201, 400]:  # 400 ham ok, mavjud bo'lishi mumkin
                track_response(response, "POST /api/v1/favorites/add/")
            else:
                track_response(response, "POST /api/v1/favorites/add/")
    
    @task(1)
    def get_favorites(self):
        """TASK 5: Sevimli e'lonlarni ko'rish (GET)"""
        if not access_token:
            return
        
        with self.client.get(
            "/api/v1/favorites/",
            headers={"Authorization": f"Bearer {access_token}"},
            catch_response=True,
            name="GET /api/v1/favorites/"
        ) as response:
            if response.status_code == 200:
                track_response(response, "GET /api/v1/favorites/")
            else:
                track_response(response, "GET /api/v1/favorites/")


if __name__ == "__main__":
    print("Locust load test faylı")
    print("Ishga tushirish: locust -f locustfile.py --host=http://localhost:8000")
