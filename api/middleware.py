import time

class RequestLoggingMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        start_time = time.time()
        
        response = self.get_response(request)
        
        duration = time.time() - start_time
        print(f"[Request] {request.method} {request.get_full_path()} - Status: {response.status_code} - Duration: {duration:.4f}s")
        
        return response
