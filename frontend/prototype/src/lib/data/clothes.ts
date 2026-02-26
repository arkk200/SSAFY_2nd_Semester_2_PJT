import type { Clothing } from '$lib/types/clothing';

import tshirtWhite from '$lib/assets/clothes/tshirt_white.png';
import tshirtStripe from '$lib/assets/clothes/tshirt_stripe.png';
import knitCrewneck from '$lib/assets/clothes/knit_crewneck.png';
import knitCable from '$lib/assets/clothes/knit_cable.png';
import shirtOxford from '$lib/assets/clothes/shirt_oxford.png';
import hoodieBlack from '$lib/assets/clothes/hoodie_black.png';

export const clothes: Clothing[] = [
	{
		id: 'tshirt-white',
		name: '베이직 화이트 티',
		category: '티셔츠',
		imageUrl: tshirtWhite,
		overlayImageUrl: tshirtWhite,
		sizes: ['XS', 'S', 'M', 'L', 'XL'],
		materials: ['면'],
		color: '#ffffff',
		price: 19000
	},
	{
		id: 'tshirt-stripe',
		name: '스트라이프 티셔츠',
		category: '티셔츠',
		imageUrl: tshirtStripe,
		overlayImageUrl: tshirtStripe,
		sizes: ['S', 'M', 'L', 'XL', '2XL'],
		materials: ['면', '폴리에스터'],
		color: '#1e3a5f',
		price: 25000
	},
	{
		id: 'knit-crewneck',
		name: '크루넥 니트',
		category: '니트',
		imageUrl: knitCrewneck,
		overlayImageUrl: knitCrewneck,
		sizes: ['S', 'M', 'L', 'XL'],
		materials: ['울', '니트'],
		color: '#c9a96e',
		price: 59000
	},
	{
		id: 'knit-cable',
		name: '케이블 니트',
		category: '니트',
		imageUrl: knitCable,
		overlayImageUrl: knitCable,
		sizes: ['M', 'L', 'XL', '2XL'],
		materials: ['니트'],
		color: '#4a4a4a',
		price: 69000
	},
	{
		id: 'shirt-oxford',
		name: '옥스퍼드 셔츠',
		category: '셔츠',
		imageUrl: shirtOxford,
		overlayImageUrl: shirtOxford,
		sizes: ['XS', 'S', 'M', 'L', 'XL', '2XL'],
		materials: ['면', '린넨'],
		color: '#a8c4e0',
		price: 45000
	},
	{
		id: 'hoodie-black',
		name: '오버핏 후드',
		category: '후드',
		imageUrl: hoodieBlack,
		overlayImageUrl: hoodieBlack,
		sizes: ['S', 'M', 'L', 'XL', '2XL'],
		materials: ['면', '폴리에스터'],
		color: '#1a1a1a',
		price: 55000
	}
];
