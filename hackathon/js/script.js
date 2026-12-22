
async function downloadVideo(title, videoUrl) {

    try {

        const response = await fetch(
            "http://localhost:3000/api/downloads",
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    title: title,
                    videoUrl: videoUrl
                })
            }
        );

        const result = await response.json();

        if (result.success) {

            const link = document.createElement("a");

            link.href = videoUrl;
            link.download = "";

            document.body.appendChild(link);
            link.click();
            link.remove();

            alert("Video added to your downloads!");

        }

    } catch (error) {

        console.error("Download error:", error);
        alert("Download failed!");

    }

}
