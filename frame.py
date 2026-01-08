#!/usr/bin/env python3
"""
Inky Impression Display Script
Modular system for displaying various information widgets
"""

import os
import sys
import glob
from datetime import datetime, timedelta
from PIL import Image, ImageDraw, ImageFont
from io import BytesIO
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
import pickle
import os.path

# Inky display imports
try:
    from inky.auto import auto
except ImportError:
    print("Error: Inky library not found. Run: curl https://get.pimoroni.com/inky | bash")
    sys.exit(1)


class DisplayWidget:
    """Base class for display widgets"""
    
    def __init__(self, x, y, width, height):
        self.x = x
        self.y = y
        self.width = width
        self.height = height
    
    def render(self, draw, fonts):
        """
        Override this method to render your widget
        
        Args:
            draw: PIL ImageDraw object
            fonts: Dictionary of loaded fonts
        """
        raise NotImplementedError("Subclasses must implement render()")


class WeatherWidget(DisplayWidget):
    """Widget for displaying weather information"""
    
    def fetch_data(self):
        """Fetch weather data from API"""
        # TODO: Implement weather API call
        # Example: OpenWeatherMap, Weather.gov, etc.
        return {
            'temperature': '72°F',
            'condition': 'Partly Cloudy',
            'humidity': '65%'
        }
    
    def render(self, draw, fonts):
        """Render weather widget"""
        data = self.fetch_data()
        
        # Draw border
        draw.rectangle(
            [(self.x, self.y), (self.x + self.width, self.y + self.height)],
            outline='black',
            width=2
        )
        
        # Draw title
        draw.text(
            (self.x + 10, self.y + 10),
            "Weather",
            fill='black',
            font=fonts['title']
        )
        
        # Draw weather data
        y_offset = self.y + 50
        draw.text(
            (self.x + 10, y_offset),
            f"Temp: {data['temperature']}",
            fill='black',
            font=fonts['body']
        )
        draw.text(
            (self.x + 10, y_offset + 30),
            f"Condition: {data['condition']}",
            fill='black',
            font=fonts['body']
        )


class CalendarWidget(DisplayWidget):
    SCOPES = ['https://www.googleapis.com/auth/calendar.readonly']
    TOKEN_FILE = '/home/zbish/frameScripts/token.pickle'

    def get_credentials(self):
        creds = None
        if os.path.exists(self.TOKEN_FILE):
            with open(self.TOKEN_FILE, 'rb') as token:
                creds = pickle.load(token)

        # Refresh if expired
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
            with open(self.TOKEN_FILE, 'wb') as token:
                pickle.dump(creds, token)

        return creds

    def fetch_data(self):
        try:
            creds = self.get_credentials()
            service = build('calendar', 'v3', credentials=creds)

            now = datetime.utcnow()
            today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
            today_end = today_start + timedelta(days=1)

            events_result = service.events().list(
                calendarId='primary',
                timeMin=today_start.isoformat() + 'Z',
                timeMax=today_end.isoformat() + 'Z',
                maxResults=10,
                singleEvents=True,
                orderBy='startTime'
            ).execute()

            events = events_result.get('items', [])

            formatted_events = []
            for event in events:
                start = event['start'].get('dateTime', event['start'].get('date'))
                if 'T' in start:
                    dt = datetime.fromisoformat(start.replace('Z', '+00:00'))
                    time_str = dt.strftime('%I:%M %p')
                else:
                    time_str = 'All Day'

                formatted_events.append({
                    'time': time_str,
                    'title': event.get('summary', 'No Title')
                })

            return formatted_events if formatted_events else [{'time': '', 'title': 'No events today'}]

        except Exception as e:
            print(f"Error fetching calendar: {e}")
            return [{'time': '', 'title': 'Calendar unavailable'}]

    def render(self, draw, fonts):
        events = self.fetch_data()
    
        draw.rectangle(
            [(self.x, self.y), (self.x + self.width, self.y + self.height)],
            outline='black',
            width=2
        )
        
        draw.text(
            (self.x + 10, self.y + 10),
            "Upcoming Events",
            fill='black',
            font=fonts['title']
        )
        
        y_offset = self.y + 50
        for event in events[:5]: 
            draw.text(
                (self.x + 10, y_offset),
                f"{event['time']} - {event['title']}",
                fill='black',
                font=fonts['small']
            )
            y_offset += 25


class ClockWidget(DisplayWidget):
    def render(self, draw, fonts):
        now = datetime.now()

        draw.rectangle(
            [(self.x, self.y), (self.x + self.width, self.y + self.height)],
            outline='black',
            width=2
        )
        
        time_str = now.strftime('%I:%M %p')
        draw.text(
            (self.x + 10, self.y + 10),
            time_str,
            fill='black',
            font=fonts['large']
        )
        
        date_str = now.strftime('%A, %B %d, %Y')
        draw.text(
            (self.x + 10, self.y + 60),
            date_str,
            fill='black',
            font=fonts['body']
        )


class PhotoWidget(DisplayWidget):
    def __init__(self, x, y, width, height, photo_dir='/home/pi/photos'):
        super().__init__(x, y, width, height)
        self.photo_dir = photo_dir
        self.last_photo_index_file = '/home/pi/.inky_photo_index'
    
    def get_next_photo(self):
        image_extensions = ['*.jpg', '*.jpeg', '*.png', '*.JPG', '*.JPEG', '*.PNG']
        
        photos = []
        for ext in image_extensions:
            photos.extend(glob.glob(os.path.join(self.photo_dir, ext)))
        
        if not photos:
            return None
        
        photos.sort()
        
        current_index = 0
        if os.path.exists(self.last_photo_index_file):
            try:
                with open(self.last_photo_index_file, 'r') as f:
                    current_index = int(f.read().strip())
            except:
                current_index = 0
        
        photo_path = photos[current_index % len(photos)]
        
        next_index = (current_index + 1) % len(photos)
        try:
            with open(self.last_photo_index_file, 'w') as f:
                f.write(str(next_index))
        except:
            pass
        
        return photo_path
    
    def crop_to_fill(self, image, target_width, target_height):
        img_width, img_height = image.size
        target_ratio = target_width / target_height
        img_ratio = img_width / img_height
        
        if img_ratio > target_ratio:
            new_width = int(img_height * target_ratio)
            left = (img_width - new_width) // 2
            image = image.crop((left, 0, left + new_width, img_height))
        else:
            new_height = int(img_width / target_ratio)
            top = (img_height - new_height) // 2
            image = image.crop((0, top, img_width, top + new_height))
        
        image = image.resize((target_width, target_height), Image.Resampling.LANCZOS)
        return image
    
    def render(self, draw, fonts):
        try:
            photo_path = self.get_next_photo()
            
            if not photo_path:
                draw.rectangle(
                    [(self.x, self.y), (self.x + self.width, self.y + self.height)],
                    outline='black',
                    fill='white',
                    width=2
                )
                draw.text(
                    (self.x + 10, self.y + self.height // 2),
                    f"No photos found in:\n{self.photo_dir}",
                    fill='black',
                    font=fonts['small']
                )
                return
            
            photo = Image.open(photo_path)
            
            try:
                from PIL import ImageOps
                photo = ImageOps.exif_transpose(photo)
            except Exception as e:
                print(f"Could not apply EXIF orientation: {e}")
            
            if photo.mode != 'RGB':
                photo = photo.convert('RGB')

            photo = self.crop_to_fill(photo, self.width, self.height)
            
            self.photo_image = photo
            self.photo_ready = True
            
        except Exception as e:
            print(f"Error loading photo: {e}")
            import traceback
            traceback.print_exc()
            draw.rectangle(
                [(self.x, self.y), (self.x + self.width, self.y + self.height)],
                outline='black',
                fill='white',
                width=2
            )
            draw.text(
                (self.x + 10, self.y + 10),
                "Photo error",
                fill='black',
                font=fonts['body']
            )


class InkyDisplay:
    def __init__(self):
        self.display = auto(ask_user=True, verbose=True)
        self.width = self.display.width
        self.height = self.display.height
        
        self.image = Image.new('RGB', (self.width, self.height), 'white')
        self.draw = ImageDraw.Draw(self.image)
        
        self.fonts = self._load_fonts()
        
        self.widgets = []
    
    def _load_fonts(self):
        font_path = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
        
        try:
            return {
                'large': ImageFont.truetype(font_path, 48),
                'title': ImageFont.truetype(font_path, 24),
                'body': ImageFont.truetype(font_path, 18),
                'small': ImageFont.truetype(font_path, 14)
            }
        except IOError:
            print("Warning: Could not load custom fonts, using default")
            return {
                'large': ImageFont.load_default(),
                'title': ImageFont.load_default(),
                'body': ImageFont.load_default(),
                'small': ImageFont.load_default()
            }
    
    def add_widget(self, widget):
        self.widgets.append(widget)
    
    def render(self):
        self.image = Image.new('RGB', (self.width, self.height), 'white')
        self.draw = ImageDraw.Draw(self.image)
        
        for widget in self.widgets:
            try:
                widget.render(self.draw, self.fonts)
                
                if isinstance(widget, PhotoWidget) and hasattr(widget, 'photo_ready') and widget.photo_ready:
                    self.image.paste(widget.photo_image, (widget.x, widget.y))
                    widget.photo_ready = False  # Reset flag
                    
            except Exception as e:
                print(f"Error rendering widget {widget.__class__.__name__}: {e}")
        
        return self.image
    
    def display_image(self, image):
        self.display.set_image(image)
        self.display.show()
    
    def update(self):
        image = self.render()
        self.display_image(image)
        print(f"Display updated at {datetime.now()}")


def main():
    try:
        display = InkyDisplay()
        
        left_two_thirds = int(display.width * 2 / 3)
        right_third_width = display.width - left_two_thirds
        
        display.add_widget(ClockWidget(
            x=10, y=10, 
            width=left_two_thirds - 20, 
            height=100
        ))
        
        display.add_widget(WeatherWidget(
            x=10, y=120,
            width=int(left_two_thirds / 2) - 20,
            height=display.height - 130
        ))
        
        display.add_widget(CalendarWidget(
            x=int(left_two_thirds / 2) + 10, y=120,
            width=int(left_two_thirds / 2) - 20,
            height=display.height - 130
        ))
        
        display.add_widget(PhotoWidget(
            x=left_two_thirds, y=0,
            width=right_third_width,
            height=display.height,
            photo_dir='/home/pi/photos'  # Change this to your photos directory
        ))
        
        display.update()
        
    except KeyboardInterrupt:
        print("\nExiting...")
    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()