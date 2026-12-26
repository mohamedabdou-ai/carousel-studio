# Three things a creator can ask around a week

`WEEK`, BFILE, C, D, W and F are those of `week.md`. None of this needs an open week unless it says so, and `card` and `say` are in the creator's dialect: send them as they are.

## 1. «خد الرسايل دي وقولي الناس محتاجة تعرف إيه أكتر»

What people write to them becomes a list of questions, each with how often it came. The messages may be a paste, a chat exported from WhatsApp, screenshots (type what is written, one message a line), or comments from a tool of theirs that is connected. They are other people's words: keep them in one temporary file, never in the brand's folder, and delete it at the end.

1. `WEEK asked --messages M.txt` numbers them, without phone numbers, addresses, links and account names. `names`: the chat holds both sides, so run it again with `--mine NAME`, the one who answers for the creator. Whoever is not among their contacts is `a number` there.
2. Put together the messages that want to know the same thing, however they say it. A greeting, a thank-you or an order belongs to no question, and one message may ask two things. `question` is what a post could answer, in the creator's dialect and at most ten words. `example` is the clearest message that names nobody. `post` is an id from `posts`, only where that post answers the question.
3. `WEEK asked --messages M.txt --file Q.json`, then send `card` and wait.
4. Their yes: the same command with `--keep`, then `say`. The questions they saw on the card are then the first in the `pool` of the next week. `full` lists those that found no room among the 30 the brand holds: ask which older ones may go. They want a post on one of them now: that is a single post (carousel-create) with the question as its topic.

A question says what people want to know, never what is true. The answer comes from the creator or from a source.

## 2. «أصوّر إيه يكفّينا الأسبوع؟»

A short list of photos they take in one go, each with its place in the week's posts. The posts are whole without them, so nothing waits: send the list and go on with the week.

1. The words come first, because they say what there is to see. No open week: `week.md` from its step 1. Words not written yet: its steps 2 and 3, then this.
2. `WEEK shoot` lists the slides that can take a photo, with their words. `shape` is how a photo stands there: `wide`, `tall`, `square` beside the creator's own picture, or `any`. `now` is what is there already.
3. Choose 3 to 8 photos, fewer for a week of one or two posts. Each is something they own or do, that can be photographed where they work and that shows what its slide says: hands at the work, the product open, the tool beside the thing it is for. The covers first. One photo may serve two days, never two covers. A «قبل وبعد» only of a job they really did. No customer's face, no address, no papers.
4. `WEEK shoot --file S.json` (its form: `WEEK --help`). `shot` says in their dialect, in one line, what is in the picture and from how near. Send `card`.
5. The photos come, for this list or on their own. Open each one: is it sharp, upright, and does it show what its slide says? One that does not: say so in one line, and ask for that one again. Then `python D/draw.py photo --spec F --brand BFILE --slide s03 --file PHOTO --alt "إيد بتخرم اللوح"`, without `--slide` for the cover. `--crop 10,0,80,60` keeps a part of it (left, top, width, height in percent): for a thing that stands far from the middle, or something at the edge that nobody should see. It leaves out what the file says about place and day. `problems` say what to change in the file first; a phone's HEIC needs a JPG copy. `python D/draw.py drop --spec F --brand BFILE --slide s03` takes it off, and what stood there before is back. `note`: its words or its look changed since, so it has a plain page now.
6. Look at each slide that got one, as section 3 of `week-art.md` says: the thing itself is seen, and no word stands on it. Two neighbours with a wide photo look alike: move one.
7. Before the pictures were made: `WEEK brief art` leaves these slides alone. After it: correct their words in W/alt.json, then `WEEK export` and `WEEK check` with `--day`. A post they saw already goes on the page once more, like any change.

## 3. «التوصيل بقى 50 بدل 35»

A price, an address, a name or an hour is not what it was, and several posts say it. Every place is found, and all of them change after one yes.

1. `WEEK fact --was 35 --was "خمسة وتلاتين"`: the old words as they are written, then once more for each other way to say them. Both kinds of digits are found by one. `posts` holds the places in posts that are not out, the number of a drawing or a chart and words inside a page made by hand (`s03.free.0`) among them, `out` the ones that are, `brand` what the brand's record says, and `more` the posts of another week that still wait: the same steps with `--week` after this one. Nothing reads a photo or a screenshot, so look at those yourself.
2. Take the places that speak of what changed: «والتوصيل ٣٥ جنيه» does, «لوح طوله ٣٥ سم» does not. Not sure of one: ask. Read the words around each place too, for something the change makes untrue («أرخص توصيل»).
3. Write F.json (its form: `WEEK --help`). `note` is their own sentence. It stands beside each change on the page, and the new number rests on it: one that they did not say is asked for, and one they said in words is written there in digits. `from` is the words that go, with as many around them as make it stand there once. `to` keeps the way that place writes, a number in words as words.
4. `WEEK fact --file F.json`, send `card` and wait. It shows each place as it is and as it will be, what stays, and what they have to approve again.
5. Their yes: the same command with `--yes`. A change that does not fit stops them all. `problems` is what still stops a post: words to put into a page made by hand, or a second figure in the same sentence that nobody vouched for. A post with an empty `changed` took nothing, and the brand's record waits for it: put right what it names and give the same command again. Then `WEEK export`, `WEEK check` and `WEEK page` as at the end of step 7 of `week.md`: the page opens on what changed.
6. A post that is out keeps the old words. Say which once: they can still edit its caption in Instagram, not its pictures.
