// Webcam capture logic for visitor check-in
window.addEventListener('DOMContentLoaded', function() {
    const video = document.getElementById('video');
    const canvas = document.getElementById('canvas');
    const captureBtn = document.getElementById('capture-btn');
    const photoData = document.getElementById('photo_data');
    const photoPreview = document.getElementById('photo-preview');

    // Start webcam
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        navigator.mediaDevices.getUserMedia({ video: true })
            .then(function(stream) {
                video.srcObject = stream;
                video.play();
            })
            .catch(function(err) {
                alert('Could not access webcam: ' + err);
            });
    } else {
        alert('Webcam not supported in this browser.');
    }

    captureBtn.addEventListener('click', function(e) {
        e.preventDefault();
        canvas.width = video.videoWidth;
        canvas.height = video.videoHeight;
        canvas.getContext('2d').drawImage(video, 0, 0, video.videoWidth, video.videoHeight);
        const dataUrl = canvas.toDataURL('image/png');
        photoData.value = dataUrl;
        photoPreview.innerHTML = '<img src="' + dataUrl + '" class="img-thumbnail" style="max-width:200px;">';
    });
}); 