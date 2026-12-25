/*!
 * GAP Grup – active.js
 * jQuery tabanlı aktivasyon scripti (jQuery 3.x)
 * Preloader · Slick 1.8 (hero slider) · WOW 1.1 · MetisMenu 2.7 ·
 * Nice-Select2 (shim) · MagnificPopup 1.1 · ScrollUp 2.4 ·
 * header scroll-shrink · mobil menü · counter · form submit
 */
(function ($) {
    'use strict';

    var $win = $(window);
    var $doc = $(document);
    var raf = window.requestAnimationFrame || function (cb) { setTimeout(cb, 16); };

    function visibleInViewport(el, ratio) {
        var r = el.getBoundingClientRect();
        if (!r || !r.width && !r.height) { return false; }
        return r.top < window.innerHeight * (ratio || 0.9) && r.bottom > 0;
    }

    $doc.ready(function () {

        /* 1) Preloader gizleme ------------------------------------------ */
        (function () {
            var $pre = $('#preloader');
            if (!$pre.length) { return; }
            var done = false;
            function hide() {
                if (done) { return; }
                done = true;
                $pre.addClass('hide loaded');
            }
            $win.on('load.activejs', function () { setTimeout(hide, 250); });
            setTimeout(hide, 4000); // ağ yavaşlarsa en geç 4 sn
        })();

        /* 2) Hero slider (Slick) ----------------------------------------- */
        function animateIn($els) {
            $els.each(function (i) {
                var $item = $(this);
                if ($item.hasClass('animated-in')) { return; }
                var delay = parseFloat($item.attr('data-delay-in') || '0') * 1000;
                setTimeout(function () {
                    $item.addClass('animated-in visible');
                }, delay + 60 + i * 60);
            });
        }

        if ($.fn.slick) {
            $('.hero-slider-2, .hero-slider').each(function () {
                var $s = $(this);
                if ($s.data('slick')) { return; }
                $s.slick({
                    dots: true,
                    arrows: false,
                    infinite: true,
                    speed: 700,
                    fade: true,
                    cssEase: 'ease',
                    autoplay: true,
                    autoplaySpeed: 5000,
                    pauseOnHover: true,
                    adaptiveHeight: true,
                    onInit: function (slick) {
                        setTimeout(function () {
                            animateIn($(slick.$slides[0]).find('.animated'));
                        }, 350);
                    },
                    beforeChange: function (slick, cur, next) {
                        var $next = $(slick.$slides[next]);
                        $next.find('.animated').removeClass('animated-in visible');
                        setTimeout(function () {
                            animateIn($next.find('.animated'));
                        }, 300);
                    }
                });
            });
        }

        /* 3) WOW.js + sayfadaki .animated[data-animation-in] elemanları -- */
        var WOWCtor = window.WOW || window.Wow;
        if (WOWCtor) {
            try {
                new WOWCtor({ boxClass: 'wow', animateClass: 'animated', offset: 60, mobile: true, live: true }).init();
            } catch (e) { /* WOW yoksa kendi tetikleyicimiz çalışır */ }
        }
        function animateVisible() {
            $('.animated:not(.animated-in)').each(function () {
                if (visibleInViewport(this, 0.92)) {
                    animateIn($(this));
                }
            });
        }
        setTimeout(animateVisible, 700); // preloader kapanınca görünür olanlar
        var animTick = false;
        $win.on('scroll.activejs resize.activejs', function () {
            if (animTick) { return; }
            animTick = true;
            raf(function () { animateVisible(); animTick = false; });
        });

        /* 4) MetisMenu – mobil menü ağacı --------------------------------- */
        if ($.fn.metisMenu) {
            try {
                $('#mobile-menu').metisMenu();
            } catch (e) { /* menü yoksa sessizce geç */ }
        }

        /* 5) Nice-Select2 (shim – hazır değilse hata vermesin) ------------ */
        (function () {
            var $sel = $('select.nice-select2, select[data-nice-select]');
            if (!$sel.length) { return; }
            var api = $.fn.niceSelect2 || $.fn.niceSelect;
            if (typeof api !== 'function') { return; }
            $sel.each(function () {
                try { api.call($(this)); } catch (e) { /* şim bozuksa native select kalır */ }
            });
        })();

        /* 6) MagnificPopup – video ve görsel popupları -------------------- */
        if ($.fn.magnificPopup) {
            var $video = $('.popup-video, .play-video');
            if ($video.length) {
                $video.magnificPopup({
                    type: 'iframe',
                    removalDelay: 200,
                    iframe: {
                        patterns: [
                            { type: 'youtube', matcher: /youtube\.com|youtu\.be/i },
                            { type: 'vimeo',   matcher: /vimeo\.com/i },
                            { type: 'dailymotion', matcher: /dailymotion\.com/i }
                        ]
                    }
                });
            }
            var $img = $('.image-popup');
            if ($img.length) {
                $img.magnificPopup({
                    type: 'image',
                    gallery: { enabled: true, navigateByImgClick: true },
                    image: { verticalFit: true }
                });
            }
        }

        /* 7) ScrollUp – yukarı çık butonu ---------------------------------- */
        if ($.fn.scrollUp) {
            try {
                $.scrollUp({
                    scrollID: 'scrollUp',
                    scrollName: 'scrollUp',
                    scrollText: 'Yukarı',
                    scrollSpeed: 450,
                    scrollTrigger: 320,
                    scrollPosition: 56
                });
            } catch (e) { /* stil yoksa sessizce geç */ }
        }

        /* 8) Header scroll shrink ------------------------------------------ */
        (function () {
            var $header = $('header.header-1');
            if (!$header.length) { return; }
            var ticking = false;
            function apply() {
                var y = $win.scrollTop();
                if (y > 60) {
                    $header.addClass('header-shrink header-sticky');
                    $header.css({ position: 'sticky', top: '0', zIndex: 999, boxShadow: '0 6px 24px rgba(15,23,42,.18)' });
                    $header.find('.logo img').css('max-height', '44px');
                    $header.find('.container').css({ 'padding-top': '8px', 'padding-bottom': '8px' });
                } else {
                    $header.removeClass('header-shrink header-sticky');
                    $header.css({ position: '', top: '', zIndex: '', boxShadow: '' });
                    $header.find('.logo img').css('max-height', '');
                    $header.find('.container').css({ 'padding-top': '', 'padding-bottom': '' });
                }
            }
            $win.on('scroll.header resize.header', function () {
                if (ticking) { return; }
                ticking = true;
                raf(function () { apply(); ticking = false; });
            });
            apply();
        })();

        /* 9) Mobil menü toggle ---------------------------------------------- */
        (function () {
            var $ham = $('#hamburger');
            var $nav = $('.mobile-nav');
            if (!$ham.length || !$nav.length) { return; }
            function openNav() {
                $nav.addClass('active open');
                $ham.addClass('active');
                $('body').addClass('nav-open').css('overflow', 'hidden');
            }
            function closeNav() {
                $nav.removeClass('active open');
                $ham.removeClass('active');
                $('body').removeClass('nav-open').css('overflow', '');
            }
            $ham.on('click', function (e) {
                e.preventDefault();
                if ($nav.hasClass('active')) { closeNav(); } else { openNav(); }
            });
            $doc.on('click', '.close-nav', closeNav);
            $doc.on('click', '#mobile-menu a', closeNav);
            $doc.on('mousedown touchstart', function (e) {
                if ($nav.hasClass('active') && !$(e.target).closest('.mobile-nav, #hamburger').length) {
                    closeNav();
                }
            });
            $win.on('resize.mobilenav', function () {
                if (window.innerWidth >= 992) { closeNav(); }
            });
        })();

        /* 10) Counter – görünüme girince sayfa ------------------------------ */
        (function () {
            var $counters = $('[data-count], .counter[data-count], .counter-num');
            if (!$counters.length) { return; }
            var started = false;
            function start() {
                if (started) { return; }
                started = true;
                $counters.each(function () {
                    var $c = $(this);
                    var target = parseFloat($c.attr('data-count')) || 0;
                    if (!target) { return; }
                    var suffix = $c.attr('data-suffix') || '';
                    var dur = parseInt($c.attr('data-duration') || '1800', 10);
                    $({ n: 0 }).animate({ n: target }, {
                        duration: dur,
                        easing: 'swing',
                        step: function (now) { $c.text(Math.floor(now) + suffix); },
                        complete: function () { $c.text(target + suffix); }
                    });
                });
            }
            function check() {
                if (started) { return; }
                $counters.each(function () {
                    if (visibleInViewport(this, 0.9)) { start(); return false; }
                });
            }
            $win.on('scroll.counter', check);
            setTimeout(check, 800);
        })();

        /* 11) Form submit – AJAX gönder + durum mesajı ---------------------- */
        $doc.on('submit', 'form.contact-form, form.iletisim-form, form[data-ajax-form]', function (e) {
            e.preventDefault();
            var $f = $(this);
            function msg(ok, text) {
                $f.next('.form-message').remove();
                $('<div class="form-message ' + (ok ? 'form-message-ok' : 'form-message-err') + '">' + text + '</div>')
                    .prependTo($f.parent().length ? $f.parent() : $('body'));
            }
            var $email = $f.find('input[name="email"], input[type="email"]');
            if ($email.length && !$.trim($email.val())) {
                msg(false, 'Lütfen geçerli bir e-posta adresi girin.');
                $email.trigger('focus');
                return;
            }
            var $btn = $f.find('[type="submit"]');
            var oldLabel = $btn.length ? $btn.text() : '';
            if ($btn.length) { $btn.prop('disabled', true).text('Gönderiliyor…'); }
            $.ajax({
                url: $f.attr('action') || window.location.href,
                type: ($f.attr('method') || 'post').toUpperCase(),
                data: $f.serialize(),
                dataType: 'html'
            }).done(function () {
                msg(true, 'Mesajınız alındı, en kısa sürede size dönüş yapacağız.');
                $f[0].reset();
            }).fail(function () {
                msg(false, 'Mesaj gönderilemedi. Lütfen iletişim bölümündeki e-posta adresinden bize ulaşın.');
            }).always(function () {
                if ($btn.length) { $btn.prop('disabled', false).text(oldLabel); }
            });
        });

        /* 12) Yumuşak çapa kaydırma ---------------------------------------- */
        $doc.on('click', 'a[href^="#"]:not([href="#"])', function (e) {
            var $t = $(this.hash);
            if (!$t.length) { return; }
            e.preventDefault();
            $('html, body').animate({ scrollTop: $t.offset().top - 80 }, 550);
        });
    });
})(jQuery);
